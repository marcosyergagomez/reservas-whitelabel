"""Availability engine aligned with EXCLUDE gist + buffers + blocks + min advance."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import (
    Appointment,
    AppointmentStatus,
    BusinessSettings,
    ScheduleBlock,
    Service,
    Staff,
    StaffService,
    WeeklySchedule,
)
from app.timeutil import as_utc, utc_now


def _interval_subtract(
    windows: list[tuple[datetime, datetime]],
    blockers: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    """Subtract blocker intervals from free windows."""
    result = list(windows)
    for b_start, b_end in blockers:
        next_result: list[tuple[datetime, datetime]] = []
        for w_start, w_end in result:
            if b_end <= w_start or b_start >= w_end:
                next_result.append((w_start, w_end))
                continue
            if w_start < b_start:
                next_result.append((w_start, b_start))
            if b_end < w_end:
                next_result.append((b_end, w_end))
        result = next_result
    return result


def _snap_up_to_step(dt: datetime, step_minutes: int, tz: ZoneInfo) -> datetime:
    """Align a UTC instant up to the next slot grid in the business timezone."""
    local = dt.astimezone(tz)
    total_minutes = local.hour * 60 + local.minute
    if local.second or local.microsecond:
        total_minutes += 1
    remainder = total_minutes % step_minutes
    if remainder:
        total_minutes += step_minutes - remainder
    if total_minutes >= 24 * 60:
        next_day = local.date() + timedelta(days=1)
        snapped = datetime(next_day.year, next_day.month, next_day.day, 0, 0, tzinfo=tz)
        return snapped.astimezone(UTC)
    snapped_local = datetime(
        local.year,
        local.month,
        local.day,
        total_minutes // 60,
        total_minutes % 60,
        tzinfo=tz,
    )
    return snapped_local.astimezone(UTC)


def _iter_slot_starts(
    window_start: datetime,
    window_end: datetime,
    total_slot_minutes: int,
    step_minutes: int,
    tz: ZoneInfo,
) -> list[datetime]:
    slot_delta = timedelta(minutes=total_slot_minutes)
    step = timedelta(minutes=step_minutes)
    starts: list[datetime] = []
    cursor = _snap_up_to_step(window_start, step_minutes, tz)
    while cursor + slot_delta <= window_end:
        starts.append(cursor)
        cursor += step
    return starts


async def get_business_settings(session: AsyncSession) -> BusinessSettings:
    result = await session.execute(select(BusinessSettings).limit(1))
    settings = result.scalar_one_or_none()
    if settings is None:
        raise LookupError("business_settings no configurado")
    return settings


async def resolve_staff_for_service(
    session: AsyncSession,
    service_id: UUID,
    staff_id: UUID | None,
) -> list[Staff]:
    if staff_id is not None:
        stmt = (
            select(Staff)
            .join(StaffService, StaffService.staff_id == Staff.id)
            .where(
                Staff.id == staff_id,
                Staff.is_active.is_(True),
                StaffService.service_id == service_id,
            )
        )
        result = await session.execute(stmt)
        staff = result.scalar_one_or_none()
        return [staff] if staff is not None else []

    stmt = (
        select(Staff)
        .join(StaffService, StaffService.staff_id == Staff.id)
        .where(
            Staff.is_active.is_(True),
            StaffService.service_id == service_id,
        )
        .order_by(Staff.name)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def compute_availability(
    session: AsyncSession,
    *,
    service_id: UUID,
    staff_id: UUID | None,
    day: date,
    ignore_appointment_id: UUID | None = None,
) -> tuple[BusinessSettings, Service, list[tuple[datetime, datetime, UUID]]]:
    """
    Return (settings, service, slots) where each slot is (start_utc, end_utc, staff_id).
    end_utc is the service end (without buffer). Occupancy uses duration+buffer.
    ignore_appointment_id: omit that confirmed row (used when validating a reschedule).
    """
    biz = await get_business_settings(session)
    service_result = await session.execute(
        select(Service).where(Service.id == service_id, Service.is_active.is_(True))
    )
    service = service_result.scalar_one_or_none()
    if service is None:
        raise LookupError("servicio_no_encontrado")

    staff_list = await resolve_staff_for_service(session, service_id, staff_id)
    if not staff_list:
        return biz, service, []

    tz = ZoneInfo(biz.timezone)
    day_start_local = datetime(day.year, day.month, day.day, tzinfo=tz)
    day_end_local = day_start_local + timedelta(days=1)
    day_start_utc = day_start_local.astimezone(UTC)
    day_end_utc = day_end_local.astimezone(UTC)

    now_utc = utc_now()
    earliest = now_utc + timedelta(hours=biz.min_advance_hours)
    latest_day = now_utc.astimezone(tz).date() + timedelta(days=biz.max_advance_days)
    if day > latest_day:
        return biz, service, []

    total_slot = service.duration_minutes + service.buffer_minutes
    step = get_settings().slot_step_minutes
    weekday = day.weekday()  # Monday=0
    staff_ids = [member.id for member in staff_list]

    schedules_by_staff: dict[UUID, list[WeeklySchedule]] = defaultdict(list)
    schedule_rows = (
        await session.execute(
            select(WeeklySchedule).where(
                WeeklySchedule.staff_id.in_(staff_ids),
                WeeklySchedule.day_of_week == weekday,
            )
        )
    ).scalars().all()
    for row in schedule_rows:
        schedules_by_staff[row.staff_id].append(row)

    block_rows = (
        await session.execute(
            select(ScheduleBlock).where(
                ScheduleBlock.start_at < day_end_utc,
                ScheduleBlock.end_at > day_start_utc,
                or_(
                    ScheduleBlock.staff_id.is_(None),
                    ScheduleBlock.staff_id.in_(staff_ids),
                ),
            )
        )
    ).scalars().all()
    global_blocks = [
        (as_utc(b.start_at), as_utc(b.end_at)) for b in block_rows if b.staff_id is None
    ]
    blocks_by_staff: dict[UUID, list[tuple[datetime, datetime]]] = defaultdict(list)
    for block in block_rows:
        if block.staff_id is not None:
            blocks_by_staff[block.staff_id].append(
                (as_utc(block.start_at), as_utc(block.end_at))
            )

    appt_filters = [
        Appointment.staff_id.in_(staff_ids),
        Appointment.status == AppointmentStatus.confirmed,
        Appointment.start_at < day_end_utc,
        Appointment.occupy_end_at > day_start_utc,
    ]
    if ignore_appointment_id is not None:
        appt_filters.append(Appointment.id != ignore_appointment_id)
    appt_rows = (
        await session.execute(select(Appointment).where(*appt_filters))
    ).scalars().all()
    appts_by_staff: dict[UUID, list[tuple[datetime, datetime]]] = defaultdict(list)
    for appt in appt_rows:
        appts_by_staff[appt.staff_id].append(
            (as_utc(appt.start_at), as_utc(appt.occupy_end_at))
        )

    slots: list[tuple[datetime, datetime, UUID]] = []
    service_delta = timedelta(minutes=service.duration_minutes)
    occupy_delta = timedelta(minutes=total_slot)

    for member in staff_list:
        work_windows: list[tuple[datetime, datetime]] = []
        for sched in schedules_by_staff.get(member.id, []):
            start_local = datetime.combine(day, sched.start_time, tzinfo=tz)
            end_local = datetime.combine(day, sched.end_time, tzinfo=tz)
            if end_local <= start_local:
                continue
            work_windows.append(
                (start_local.astimezone(UTC), end_local.astimezone(UTC))
            )
        if not work_windows:
            continue

        blockers = (
            list(global_blocks)
            + list(blocks_by_staff.get(member.id, []))
            + list(appts_by_staff.get(member.id, []))
        )
        free = _interval_subtract(work_windows, blockers)

        for w_start, w_end in free:
            for start in _iter_slot_starts(w_start, w_end, total_slot, step, tz):
                if start < earliest:
                    continue
                if start + occupy_delta > w_end:
                    continue
                slots.append((start, start + service_delta, member.id))

    slots.sort(key=lambda item: (item[0], item[2]))
    return biz, service, slots
