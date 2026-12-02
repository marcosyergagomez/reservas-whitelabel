"""Admin use-cases: agenda, status, blocks, services, staff, schedules, settings."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agenda_lock import lock_agenda
from app.availability import get_business_settings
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
from app.schemas import (
    AdminAppointmentOut,
    BlockCreate,
    BlockOut,
    ServiceAdminOut,
    ServiceCreate,
    ServiceUpdate,
    SettingsUpdate,
    StaffAdminOut,
    StaffCreate,
    StaffUpdate,
    WeeklyScheduleCreate,
    WeeklyScheduleOut,
    WeeklyScheduleUpdate,
)
from app.timeutil import as_utc, truncate_to_minute


class AdminError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _staff_out(member: Staff) -> StaffAdminOut:
    return StaffAdminOut(
        id=member.id,
        name=member.name,
        role_title=member.role_title,
        avatar_url=member.avatar_url,
        email=member.email,
        is_active=member.is_active,
        service_ids=[link.service_id for link in member.service_links],
    )


def _appointment_out(appt: Appointment, timezone_name: str) -> AdminAppointmentOut:
    return AdminAppointmentOut(
        id=appt.id,
        service_id=appt.service_id,
        service_name=appt.service.name,
        staff_id=appt.staff_id,
        staff_name=appt.staff.name,
        client_name=appt.client_name,
        client_email=appt.client_email,
        client_phone=appt.client_phone,
        start_at=appt.start_at,
        end_at=appt.end_at,
        status=appt.status,
        notes=appt.notes,
        timezone=timezone_name,
    )


async def list_admin_appointments(
    session: AsyncSession,
    *,
    from_at: datetime,
    to_at: datetime,
    staff_id: UUID | None,
) -> list[AdminAppointmentOut]:
    biz = await get_business_settings(session)
    start = truncate_to_minute(from_at)
    end = truncate_to_minute(to_at)
    if end <= start:
        raise AdminError("El rango 'to' debe ser posterior a 'from'.", 422)
    # Cap range to keep admin agenda queries cheap and avoid accidental full-table scans.
    if end - start > timedelta(days=62):
        raise AdminError("El rango máximo de agenda es de 62 días.", 422)

    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.service), selectinload(Appointment.staff))
        .where(Appointment.start_at >= start, Appointment.start_at < end)
        .order_by(Appointment.start_at)
    )
    if staff_id is not None:
        stmt = stmt.where(Appointment.staff_id == staff_id)

    rows = (await session.execute(stmt)).scalars().all()
    return [_appointment_out(row, biz.timezone) for row in rows]


async def patch_appointment_status(
    session: AsyncSession,
    appointment_id: UUID,
    new_status: AppointmentStatus,
) -> AdminAppointmentOut:
    biz = await get_business_settings(session)
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.service), selectinload(Appointment.staff))
        .where(Appointment.id == appointment_id)
    )
    appt = (await session.execute(stmt)).scalar_one_or_none()
    if appt is None:
        raise AdminError("No encontramos esa cita.", 404)

    if appt.status == new_status:
        return _appointment_out(appt, biz.timezone)

    if appt.status == AppointmentStatus.cancelled and new_status == AppointmentStatus.confirmed:
        raise AdminError(
            "No se puede reabrir una cita cancelada desde el panel. Crea una nueva reserva.",
            409,
        )

    if (
        appt.status in {AppointmentStatus.completed, AppointmentStatus.no_show}
        and new_status == AppointmentStatus.confirmed
    ):
        raise AdminError(
            "No se puede volver a confirmar una cita ya cerrada.",
            409,
        )

    appt.status = new_status
    await session.commit()
    loaded = (
        await session.execute(
            select(Appointment)
            .options(selectinload(Appointment.service), selectinload(Appointment.staff))
            .where(Appointment.id == appointment_id)
        )
    ).scalar_one()
    return _appointment_out(loaded, biz.timezone)


async def create_block(session: AsyncSession, data: BlockCreate) -> BlockOut:
    start = truncate_to_minute(data.start_at)
    end = truncate_to_minute(data.end_at)
    if end <= start:
        raise AdminError("El fin del bloqueo debe ser posterior al inicio.", 422)

    if data.staff_id is not None:
        staff = (
            await session.execute(select(Staff).where(Staff.id == data.staff_id))
        ).scalar_one_or_none()
        if staff is None:
            raise AdminError("Profesional no encontrado.", 404)

    # Same locks as booking so a block cannot land mid-reservation.
    await lock_agenda(session, data.staff_id)

    block = ScheduleBlock(
        id=uuid4(),
        staff_id=data.staff_id,
        start_at=as_utc(start),
        end_at=as_utc(end),
        reason=data.reason.strip() if data.reason else None,
    )
    session.add(block)
    await session.commit()
    await session.refresh(block)
    return BlockOut.model_validate(block)


async def list_services_admin(session: AsyncSession) -> list[ServiceAdminOut]:
    rows = (
        await session.execute(select(Service).order_by(Service.name))
    ).scalars().all()
    return [ServiceAdminOut.model_validate(row) for row in rows]


async def create_service(session: AsyncSession, data: ServiceCreate) -> ServiceAdminOut:
    service = Service(
        id=uuid4(),
        name=data.name.strip(),
        description=data.description.strip() if data.description else None,
        duration_minutes=data.duration_minutes,
        buffer_minutes=data.buffer_minutes,
        price_cents=data.price_cents,
        is_active=data.is_active,
    )
    session.add(service)
    await session.commit()
    await session.refresh(service)
    return ServiceAdminOut.model_validate(service)


async def update_service(
    session: AsyncSession,
    service_id: UUID,
    data: ServiceUpdate,
) -> ServiceAdminOut:
    service = (
        await session.execute(select(Service).where(Service.id == service_id))
    ).scalar_one_or_none()
    if service is None:
        raise AdminError("Servicio no encontrado.", 404)

    payload = data.model_dump(exclude_unset=True)
    buffer_changed = (
        "buffer_minutes" in payload
        and payload["buffer_minutes"] != service.buffer_minutes
    )
    duration_changed = (
        "duration_minutes" in payload
        and payload["duration_minutes"] != service.duration_minutes
    )

    if "name" in payload and payload["name"] is not None:
        service.name = str(payload["name"]).strip()
    if "description" in payload:
        raw = payload["description"]
        service.description = raw.strip() if isinstance(raw, str) and raw else None
    if "duration_minutes" in payload and payload["duration_minutes"] is not None:
        service.duration_minutes = int(payload["duration_minutes"])
    if "buffer_minutes" in payload and payload["buffer_minutes"] is not None:
        service.buffer_minutes = int(payload["buffer_minutes"])
    if "price_cents" in payload and payload["price_cents"] is not None:
        service.price_cents = int(payload["price_cents"])
    if "is_active" in payload and payload["is_active"] is not None:
        service.is_active = bool(payload["is_active"])

    if buffer_changed or duration_changed:
        # SPEC requires occupy_end_at recalc when buffer changes. Also keep end_at
        # coherent if duration is edited: recompute from start for confirmed ones.
        stmt = select(Appointment).where(
            Appointment.service_id == service.id,
            Appointment.status == AppointmentStatus.confirmed,
        )
        for appt in (await session.execute(stmt)).scalars().all():
            if duration_changed:
                appt.end_at = appt.start_at + timedelta(minutes=service.duration_minutes)
            appt.occupy_end_at = appt.end_at + timedelta(minutes=service.buffer_minutes)

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AdminError(
            "El nuevo buffer/duración solapa citas confirmadas. "
            "Reprograma o cancela las conflictivas antes de guardar.",
            409,
        ) from exc
    await session.refresh(service)
    return ServiceAdminOut.model_validate(service)


async def list_staff_admin(session: AsyncSession) -> list[StaffAdminOut]:
    stmt = (
        select(Staff)
        .options(selectinload(Staff.service_links))
        .order_by(Staff.name)
    )
    rows = (await session.execute(stmt)).scalars().unique().all()
    return [_staff_out(row) for row in rows]


async def _set_staff_services(
    session: AsyncSession,
    staff_id: UUID,
    service_ids: list[UUID],
) -> None:
    unique_ids = list(dict.fromkeys(service_ids))
    if unique_ids:
        found = (
            await session.execute(select(Service.id).where(Service.id.in_(unique_ids)))
        ).scalars().all()
        if len(found) != len(unique_ids):
            raise AdminError("Uno o más servicios no existen.", 404)

    await session.execute(delete(StaffService).where(StaffService.staff_id == staff_id))
    for sid in unique_ids:
        session.add(StaffService(staff_id=staff_id, service_id=sid))


async def create_staff(session: AsyncSession, data: StaffCreate) -> StaffAdminOut:
    member = Staff(
        id=uuid4(),
        name=data.name.strip(),
        role_title=data.role_title.strip(),
        avatar_url=data.avatar_url,
        email=str(data.email).lower() if data.email else None,
        is_active=data.is_active,
    )
    session.add(member)
    await session.flush()
    await _set_staff_services(session, member.id, data.service_ids)
    await session.commit()

    loaded = (
        await session.execute(
            select(Staff)
            .options(selectinload(Staff.service_links))
            .where(Staff.id == member.id)
        )
    ).scalar_one()
    return _staff_out(loaded)


async def update_staff(
    session: AsyncSession,
    staff_id: UUID,
    data: StaffUpdate,
) -> StaffAdminOut:
    member = (
        await session.execute(
            select(Staff)
            .options(selectinload(Staff.service_links))
            .where(Staff.id == staff_id)
        )
    ).scalar_one_or_none()
    if member is None:
        raise AdminError("Profesional no encontrado.", 404)

    payload = data.model_dump(exclude_unset=True)
    if "name" in payload and payload["name"] is not None:
        member.name = str(payload["name"]).strip()
    if "role_title" in payload and payload["role_title"] is not None:
        member.role_title = str(payload["role_title"]).strip()
    if "avatar_url" in payload:
        member.avatar_url = payload["avatar_url"]
    if "email" in payload:
        raw = payload["email"]
        member.email = str(raw).lower() if raw else None
    if "is_active" in payload and payload["is_active"] is not None:
        member.is_active = bool(payload["is_active"])
    if "service_ids" in payload and payload["service_ids"] is not None:
        await _set_staff_services(session, member.id, list(payload["service_ids"]))

    await session.commit()
    loaded = (
        await session.execute(
            select(Staff)
            .options(selectinload(Staff.service_links))
            .where(Staff.id == staff_id)
        )
    ).scalar_one()
    return _staff_out(loaded)


def _validate_schedule_window(day_of_week: int, start_t: time, end_t: time) -> None:
    if not (0 <= day_of_week <= 6):
        raise AdminError("El día de la semana debe estar entre 0 (lunes) y 6 (domingo).", 422)
    if end_t <= start_t:
        raise AdminError("La hora de fin debe ser posterior a la de inicio.", 422)


async def list_schedules(session: AsyncSession, staff_id: UUID) -> list[WeeklyScheduleOut]:
    staff = (
        await session.execute(select(Staff).where(Staff.id == staff_id))
    ).scalar_one_or_none()
    if staff is None:
        raise AdminError("Profesional no encontrado.", 404)

    rows = (
        await session.execute(
            select(WeeklySchedule)
            .where(WeeklySchedule.staff_id == staff_id)
            .order_by(WeeklySchedule.day_of_week, WeeklySchedule.start_time)
        )
    ).scalars().all()
    return [WeeklyScheduleOut.model_validate(row) for row in rows]


async def create_schedule(
    session: AsyncSession,
    staff_id: UUID,
    data: WeeklyScheduleCreate,
) -> WeeklyScheduleOut:
    staff = (
        await session.execute(select(Staff).where(Staff.id == staff_id))
    ).scalar_one_or_none()
    if staff is None:
        raise AdminError("Profesional no encontrado.", 404)

    _validate_schedule_window(data.day_of_week, data.start_time, data.end_time)
    row = WeeklySchedule(
        id=uuid4(),
        staff_id=staff_id,
        day_of_week=data.day_of_week,
        start_time=data.start_time,
        end_time=data.end_time,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return WeeklyScheduleOut.model_validate(row)


async def update_schedule(
    session: AsyncSession,
    schedule_id: UUID,
    data: WeeklyScheduleUpdate,
) -> WeeklyScheduleOut:
    row = (
        await session.execute(select(WeeklySchedule).where(WeeklySchedule.id == schedule_id))
    ).scalar_one_or_none()
    if row is None:
        raise AdminError("Horario no encontrado.", 404)

    payload = data.model_dump(exclude_unset=True)
    day = int(payload["day_of_week"]) if "day_of_week" in payload else row.day_of_week
    start_t: time = (
        payload["start_time"] if "start_time" in payload else row.start_time
    )
    end_t: time = payload["end_time"] if "end_time" in payload else row.end_time
    _validate_schedule_window(day, start_t, end_t)

    row.day_of_week = day
    row.start_time = start_t
    row.end_time = end_t
    await session.commit()
    await session.refresh(row)
    return WeeklyScheduleOut.model_validate(row)


async def delete_schedule(session: AsyncSession, schedule_id: UUID) -> None:
    row = (
        await session.execute(select(WeeklySchedule).where(WeeklySchedule.id == schedule_id))
    ).scalar_one_or_none()
    if row is None:
        raise AdminError("Horario no encontrado.", 404)
    await session.delete(row)
    await session.commit()


async def get_settings_admin(session: AsyncSession) -> BusinessSettings:
    return await get_business_settings(session)


async def update_settings(session: AsyncSession, data: SettingsUpdate) -> BusinessSettings:
    biz = await get_business_settings(session)
    payload = data.model_dump(exclude_unset=True)

    if "business_name" in payload and payload["business_name"] is not None:
        biz.business_name = str(payload["business_name"]).strip()
    if "primary_color" in payload and payload["primary_color"] is not None:
        biz.primary_color = str(payload["primary_color"]).strip()
    if "logo_url" in payload:
        biz.logo_url = payload["logo_url"]
    if "timezone" in payload and payload["timezone"] is not None:
        biz.timezone = str(payload["timezone"]).strip()
    if "min_advance_hours" in payload and payload["min_advance_hours"] is not None:
        biz.min_advance_hours = int(payload["min_advance_hours"])
    if "max_advance_days" in payload and payload["max_advance_days"] is not None:
        biz.max_advance_days = int(payload["max_advance_days"])
    if "cancellation_limit_hours" in payload and payload["cancellation_limit_hours"] is not None:
        biz.cancellation_limit_hours = int(payload["cancellation_limit_hours"])
    if "contact_phone" in payload:
        biz.contact_phone = payload["contact_phone"]
    if "address" in payload:
        biz.address = payload["address"]

    labels = dict(biz.niche_labels or {})
    if "niche_label_staff" in payload and payload["niche_label_staff"] is not None:
        labels["staff"] = str(payload["niche_label_staff"]).strip()
    if "niche_label_service" in payload and payload["niche_label_service"] is not None:
        labels["service"] = str(payload["niche_label_service"]).strip()
    biz.niche_labels = labels

    await session.commit()
    await session.refresh(biz)
    return biz
