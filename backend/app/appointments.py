"""Create / manage / cancel appointments. Overlaps are enforced by PostgreSQL."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.availability import (
    compute_availability,
    get_business_settings,
    resolve_staff_for_service,
)
from app.config import get_settings
from app.mail import AppointmentMailPayload, send_appointment_confirmation
from app.models import Appointment, AppointmentStatus, ScheduleBlock, Service, Staff
from app.schemas import (
    AppointmentCreate,
    AppointmentCreated,
    AppointmentPublic,
    AppointmentReschedule,
)
from app.timeutil import as_utc, truncate_to_minute, utc_now

# PostgreSQL exclusion_violation
_EXCLUSION_SQLSTATE = "23P01"


class AppointmentError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _new_cancel_token() -> str:
    return secrets.token_urlsafe(32)


def _manage_url(token: str) -> str:
    base = get_settings().public_base_url.rstrip("/")
    return f"{base}/cita/{token}"


def _format_local(dt: datetime, tz_name: str) -> str:
    local = as_utc(dt).astimezone(ZoneInfo(tz_name))
    return local.strftime("%d/%m/%Y %H:%M")


def _to_public(
    appt: Appointment,
    *,
    timezone_name: str,
    manage_url: str | None,
) -> AppointmentPublic:
    return AppointmentPublic(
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
        manage_url=manage_url,
    )


def _to_created(
    appt: Appointment,
    *,
    timezone_name: str,
    email_sent: bool = True,
) -> AppointmentCreated:
    return AppointmentCreated(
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
        manage_url=_manage_url(appt.cancel_token),
        cancel_token=appt.cancel_token,
        email_sent=email_sent,
    )


async def _plan_slot(
    session: AsyncSession,
    *,
    service: Service,
    staff_id: UUID | None,
    start_utc: datetime,
    ignore_appointment_id: UUID | None = None,
) -> tuple[Staff, datetime, datetime]:
    """Resolve staff + end/occupy datetimes for a concrete start, or raise 409."""
    biz = await get_business_settings(session)
    end_utc = start_utc + timedelta(minutes=service.duration_minutes)
    occupy_end_utc = end_utc + timedelta(minutes=service.buffer_minutes)
    local_day = start_utc.astimezone(ZoneInfo(biz.timezone)).date()

    staff_candidates = await resolve_staff_for_service(session, service.id, staff_id)
    if not staff_candidates:
        raise AppointmentError(
            "profesional_no_disponible",
            "No hay profesional disponible para este servicio.",
            404,
        )

    _, _, slots = await compute_availability(
        session,
        service_id=service.id,
        staff_id=staff_id,
        day=local_day,
        ignore_appointment_id=ignore_appointment_id,
    )
    staff_with_slot = {sid for s_start, _, sid in slots if s_start == start_utc}
    chosen = next((member for member in staff_candidates if member.id in staff_with_slot), None)
    if chosen is None:
        raise AppointmentError(
            "hueco_no_disponible",
            "El horario seleccionado ya no está disponible.",
            409,
        )
    return chosen, end_utc, occupy_end_utc


async def _assert_no_blocking_schedule(
    session: AsyncSession,
    *,
    staff_id: UUID,
    start_utc: datetime,
    occupy_end_utc: datetime,
) -> None:
    """Re-check blocks inside the write path (mitigates TOCTOU vs admin blocks)."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"staff-agenda:{staff_id}"},
    )
    hit = (
        await session.execute(
            select(ScheduleBlock.id)
            .where(
                ScheduleBlock.start_at < occupy_end_utc,
                ScheduleBlock.end_at > start_utc,
                or_(
                    ScheduleBlock.staff_id.is_(None),
                    ScheduleBlock.staff_id == staff_id,
                ),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if hit is not None:
        raise AppointmentError(
            "hueco_no_disponible",
            "El horario seleccionado ya no está disponible.",
            409,
        )


def _is_exclusion_violation(exc: IntegrityError) -> bool:
    orig = getattr(exc, "orig", None)
    sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    if sqlstate == _EXCLUSION_SQLSTATE:
        return True
    detail = str(orig if orig is not None else exc).lower()
    return (
        "no_overlapping_confirmed_appointments" in detail
        or "exclusion" in detail
        or "23p01" in detail
    )


async def create_appointment(
    session: AsyncSession,
    data: AppointmentCreate,
) -> AppointmentCreated:
    biz = await get_business_settings(session)
    service = (
        await session.execute(
            select(Service).where(Service.id == data.service_id, Service.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if service is None:
        raise AppointmentError("servicio_no_encontrado", "El servicio no está disponible.", 404)

    start_utc = truncate_to_minute(data.start_at)
    chosen, end_utc, occupy_end_utc = await _plan_slot(
        session,
        service=service,
        staff_id=data.staff_id,
        start_utc=start_utc,
    )
    await _assert_no_blocking_schedule(
        session,
        staff_id=chosen.id,
        start_utc=start_utc,
        occupy_end_utc=occupy_end_utc,
    )

    token = _new_cancel_token()
    appointment = Appointment(
        service_id=service.id,
        staff_id=chosen.id,
        client_name=data.client_name.strip(),
        client_email=str(data.client_email).lower(),
        client_phone=data.client_phone.strip(),
        start_at=start_utc,
        end_at=end_utc,
        occupy_end_at=occupy_end_utc,
        status=AppointmentStatus.confirmed,
        cancel_token=token,
        notes=data.notes.strip() if data.notes else None,
    )
    session.add(appointment)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if _is_exclusion_violation(exc):
            raise AppointmentError(
                "conflicto_agenda",
                "Ese horario acaba de ser reservado. Elige otro hueco.",
                409,
            ) from exc
        raise AppointmentError(
            "conflicto_datos",
            "No se pudo guardar la cita por un conflicto de datos.",
            409,
        ) from exc

    await session.commit()

    loaded = await get_appointment_by_id(session, appointment.id)
    if loaded is None:
        raise AppointmentError(
            "cita_no_recuperada",
            "La cita se creó pero no se pudo cargar. Inténtalo de nuevo.",
            500,
        )

    email_sent = await send_appointment_confirmation(
        AppointmentMailPayload(
            to_email=loaded.client_email,
            client_name=loaded.client_name,
            business_name=biz.business_name,
            service_name=loaded.service.name,
            staff_name=loaded.staff.name,
            start_local=_format_local(loaded.start_at, biz.timezone),
            manage_url=_manage_url(loaded.cancel_token),
        )
    )

    return _to_created(loaded, timezone_name=biz.timezone, email_sent=email_sent)


async def get_appointment_by_id(
    session: AsyncSession,
    appointment_id: UUID,
) -> Appointment | None:
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.service), selectinload(Appointment.staff))
        .where(Appointment.id == appointment_id)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_appointment_by_token(
    session: AsyncSession,
    cancel_token: str,
) -> AppointmentCreated:
    biz = await get_business_settings(session)
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.service), selectinload(Appointment.staff))
        .where(Appointment.cancel_token == cancel_token)
    )
    appt = (await session.execute(stmt)).scalar_one_or_none()
    if appt is None:
        raise AppointmentError("cita_no_encontrada", "No encontramos esa cita.", 404)
    return _to_created(appt, timezone_name=biz.timezone)


async def cancel_appointment_by_token(
    session: AsyncSession,
    cancel_token: str,
) -> AppointmentPublic:
    biz = await get_business_settings(session)
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.service), selectinload(Appointment.staff))
        .where(Appointment.cancel_token == cancel_token)
    )
    appt = (await session.execute(stmt)).scalar_one_or_none()
    if appt is None:
        raise AppointmentError("cita_no_encontrada", "No encontramos esa cita.", 404)

    if appt.status == AppointmentStatus.cancelled:
        raise AppointmentError("cita_ya_cancelada", "Esta cita ya está cancelada.", 409)

    if appt.status != AppointmentStatus.confirmed:
        raise AppointmentError(
            "cita_no_cancelable",
            "Esta cita no se puede cancelar en su estado actual.",
            409,
        )

    now = utc_now()
    limit = as_utc(appt.start_at) - timedelta(hours=biz.cancellation_limit_hours)
    if now > limit:
        raise AppointmentError(
            "fuera_de_plazo",
            (
                f"No se puede cancelar con menos de "
                f"{biz.cancellation_limit_hours} horas de antelación."
            ),
            409,
        )

    appt.status = AppointmentStatus.cancelled
    await session.commit()

    return _to_public(appt, timezone_name=biz.timezone, manage_url=None)


async def reschedule_appointment_by_token(
    session: AsyncSession,
    cancel_token: str,
    data: AppointmentReschedule,
) -> AppointmentCreated:
    biz = await get_business_settings(session)
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.service), selectinload(Appointment.staff))
        .where(Appointment.cancel_token == cancel_token)
    )
    appt = (await session.execute(stmt)).scalar_one_or_none()
    if appt is None:
        raise AppointmentError("cita_no_encontrada", "No encontramos esa cita.", 404)

    if appt.status == AppointmentStatus.cancelled:
        raise AppointmentError(
            "cita_no_reprogramable",
            "Esta cita no se puede reprogramar en su estado actual.",
            409,
        )

    if appt.status != AppointmentStatus.confirmed:
        raise AppointmentError(
            "cita_no_reprogramable",
            "Esta cita no se puede reprogramar en su estado actual.",
            409,
        )

    now = utc_now()
    limit = as_utc(appt.start_at) - timedelta(hours=biz.cancellation_limit_hours)
    if now > limit:
        raise AppointmentError(
            "fuera_de_plazo",
            (
                f"No se puede cambiar con menos de "
                f"{biz.cancellation_limit_hours} horas de antelación."
            ),
            409,
        )

    service = (
        await session.execute(
            select(Service).where(Service.id == appt.service_id, Service.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if service is None:
        raise AppointmentError("servicio_no_encontrado", "El servicio no está disponible.", 404)

    start_utc = truncate_to_minute(data.start_at)
    chosen, end_utc, occupy_end_utc = await _plan_slot(
        session,
        service=service,
        staff_id=data.staff_id,
        start_utc=start_utc,
        ignore_appointment_id=appt.id,
    )
    await _assert_no_blocking_schedule(
        session,
        staff_id=chosen.id,
        start_utc=start_utc,
        occupy_end_utc=occupy_end_utc,
    )

    appt.staff_id = chosen.id
    appt.start_at = start_utc
    appt.end_at = end_utc
    appt.occupy_end_at = occupy_end_utc

    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if _is_exclusion_violation(exc):
            raise AppointmentError(
                "conflicto_agenda",
                "Ese horario acaba de ser reservado. Elige otro hueco.",
                409,
            ) from exc
        raise AppointmentError(
            "conflicto_datos",
            "No se pudo guardar la cita por un conflicto de datos.",
            409,
        ) from exc

    await session.commit()

    loaded = await get_appointment_by_id(session, appt.id)
    if loaded is None:
        raise AppointmentError(
            "cita_no_recuperada",
            "La cita se actualizó pero no se pudo cargar. Inténtalo de nuevo.",
            500,
        )

    email_sent = await send_appointment_confirmation(
        AppointmentMailPayload(
            to_email=loaded.client_email,
            client_name=loaded.client_name,
            business_name=biz.business_name,
            service_name=loaded.service.name,
            staff_name=loaded.staff.name,
            start_local=_format_local(loaded.start_at, biz.timezone),
            manage_url=_manage_url(loaded.cancel_token),
            subject_prefix="Cita actualizada",
        )
    )
    return _to_created(loaded, timezone_name=biz.timezone, email_sent=email_sent)
