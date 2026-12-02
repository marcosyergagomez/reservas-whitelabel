"""Admin REST contract (SPEC §6)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app import admin as admin_svc
from app.admin_auth import create_admin_token, require_admin, verify_admin_password
from app.config import get_settings
from app.db import get_session
from app.schemas import (
    AdminAppointmentOut,
    AdminLoginRequest,
    AdminTokenResponse,
    AppointmentStatusPatch,
    BlockCreate,
    BlockOut,
    ConfigResponse,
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

router = APIRouter(prefix="/admin", tags=["admin"])


def _raise_admin(exc: admin_svc.AdminError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/login", response_model=AdminTokenResponse)
async def admin_login(body: AdminLoginRequest) -> AdminTokenResponse:
    if not verify_admin_password(body.password):
        raise HTTPException(status_code=401, detail="Contraseña incorrecta.")
    return AdminTokenResponse(access_token=create_admin_token())


@router.post("/demo-login", response_model=AdminTokenResponse)
async def admin_demo_login() -> AdminTokenResponse:
    if not get_settings().demo_mode:
        raise HTTPException(status_code=404, detail="Acceso demo no disponible.")
    return AdminTokenResponse(access_token=create_admin_token())


@router.get(
    "/appointments",
    response_model=list[AdminAppointmentOut],
    dependencies=[Depends(require_admin)],
)
async def admin_list_appointments(
    from_: Annotated[datetime, Query(alias="from")],
    to: datetime,
    staff_id: UUID | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[AdminAppointmentOut]:
    if from_.tzinfo is None or from_.utcoffset() is None:
        raise HTTPException(
            status_code=422,
            detail="from debe incluir zona horaria (offset o Z).",
        )
    if to.tzinfo is None or to.utcoffset() is None:
        raise HTTPException(
            status_code=422,
            detail="to debe incluir zona horaria (offset o Z).",
        )
    try:
        return await admin_svc.list_admin_appointments(
            session, from_at=from_, to_at=to, staff_id=staff_id
        )
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.patch(
    "/appointments/{appointment_id}/status",
    response_model=AdminAppointmentOut,
    dependencies=[Depends(require_admin)],
)
async def admin_patch_status(
    appointment_id: UUID,
    body: AppointmentStatusPatch,
    session: AsyncSession = Depends(get_session),
) -> AdminAppointmentOut:
    try:
        return await admin_svc.patch_appointment_status(
            session, appointment_id, body.status
        )
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.post(
    "/blocks",
    response_model=BlockOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def admin_create_block(
    body: BlockCreate,
    session: AsyncSession = Depends(get_session),
) -> BlockOut:
    try:
        return await admin_svc.create_block(session, body)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.get(
    "/services",
    response_model=list[ServiceAdminOut],
    dependencies=[Depends(require_admin)],
)
async def admin_list_services(
    session: AsyncSession = Depends(get_session),
) -> list[ServiceAdminOut]:
    return await admin_svc.list_services_admin(session)


@router.post(
    "/services",
    response_model=ServiceAdminOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def admin_create_service(
    body: ServiceCreate,
    session: AsyncSession = Depends(get_session),
) -> ServiceAdminOut:
    return await admin_svc.create_service(session, body)


@router.patch(
    "/services/{service_id}",
    response_model=ServiceAdminOut,
    dependencies=[Depends(require_admin)],
)
async def admin_update_service(
    service_id: UUID,
    body: ServiceUpdate,
    session: AsyncSession = Depends(get_session),
) -> ServiceAdminOut:
    try:
        return await admin_svc.update_service(session, service_id, body)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.get(
    "/staff",
    response_model=list[StaffAdminOut],
    dependencies=[Depends(require_admin)],
)
async def admin_list_staff(
    session: AsyncSession = Depends(get_session),
) -> list[StaffAdminOut]:
    return await admin_svc.list_staff_admin(session)


@router.post(
    "/staff",
    response_model=StaffAdminOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def admin_create_staff(
    body: StaffCreate,
    session: AsyncSession = Depends(get_session),
) -> StaffAdminOut:
    try:
        return await admin_svc.create_staff(session, body)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.patch(
    "/staff/{staff_id}",
    response_model=StaffAdminOut,
    dependencies=[Depends(require_admin)],
)
async def admin_update_staff(
    staff_id: UUID,
    body: StaffUpdate,
    session: AsyncSession = Depends(get_session),
) -> StaffAdminOut:
    try:
        return await admin_svc.update_staff(session, staff_id, body)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.get(
    "/staff/{staff_id}/schedules",
    response_model=list[WeeklyScheduleOut],
    dependencies=[Depends(require_admin)],
)
async def admin_list_schedules(
    staff_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[WeeklyScheduleOut]:
    try:
        return await admin_svc.list_schedules(session, staff_id)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.post(
    "/staff/{staff_id}/schedules",
    response_model=WeeklyScheduleOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def admin_create_schedule(
    staff_id: UUID,
    body: WeeklyScheduleCreate,
    session: AsyncSession = Depends(get_session),
) -> WeeklyScheduleOut:
    try:
        return await admin_svc.create_schedule(session, staff_id, body)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.patch(
    "/schedules/{schedule_id}",
    response_model=WeeklyScheduleOut,
    dependencies=[Depends(require_admin)],
)
async def admin_update_schedule(
    schedule_id: UUID,
    body: WeeklyScheduleUpdate,
    session: AsyncSession = Depends(get_session),
) -> WeeklyScheduleOut:
    try:
        return await admin_svc.update_schedule(session, schedule_id, body)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.delete(
    "/schedules/{schedule_id}",
    status_code=204,
    dependencies=[Depends(require_admin)],
)
async def admin_delete_schedule(
    schedule_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> None:
    try:
        await admin_svc.delete_schedule(session, schedule_id)
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover


@router.get(
    "/settings",
    response_model=ConfigResponse,
    dependencies=[Depends(require_admin)],
)
async def admin_get_settings(
    session: AsyncSession = Depends(get_session),
) -> ConfigResponse:
    try:
        biz = await admin_svc.get_settings_admin(session)
    except LookupError as exc:
        raise HTTPException(status_code=503, detail="Negocio no configurado.") from exc
    labels = biz.niche_labels or {}
    return ConfigResponse(
        business_name=biz.business_name,
        niche_label_staff=str(labels.get("staff", "Profesional")),
        niche_label_service=str(labels.get("service", "Servicio")),
        primary_color=biz.primary_color,
        logo_url=biz.logo_url,
        timezone=biz.timezone,
        min_advance_hours=biz.min_advance_hours,
        max_advance_days=biz.max_advance_days,
        cancellation_limit_hours=biz.cancellation_limit_hours,
        contact_phone=biz.contact_phone,
        address=biz.address,
        demo_mode=get_settings().demo_mode,
    )


@router.patch(
    "/settings",
    response_model=ConfigResponse,
    dependencies=[Depends(require_admin)],
)
async def admin_patch_settings(
    body: SettingsUpdate,
    session: AsyncSession = Depends(get_session),
) -> ConfigResponse:
    try:
        biz = await admin_svc.update_settings(session, body)
    except LookupError as exc:
        raise HTTPException(status_code=503, detail="Negocio no configurado.") from exc
    except admin_svc.AdminError as exc:
        _raise_admin(exc)
        raise  # pragma: no cover
    labels = biz.niche_labels or {}
    return ConfigResponse(
        business_name=biz.business_name,
        niche_label_staff=str(labels.get("staff", "Profesional")),
        niche_label_service=str(labels.get("service", "Servicio")),
        primary_color=biz.primary_color,
        logo_url=biz.logo_url,
        timezone=biz.timezone,
        min_advance_hours=biz.min_advance_hours,
        max_advance_days=biz.max_advance_days,
        cancellation_limit_hours=biz.cancellation_limit_hours,
        contact_phone=biz.contact_phone,
        address=biz.address,
        demo_mode=get_settings().demo_mode,
    )
