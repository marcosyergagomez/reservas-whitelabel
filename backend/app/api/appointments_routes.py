"""Public appointment create / manage / cancel / reschedule."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.appointments import (
    cancel_appointment_by_token,
    create_appointment,
    get_appointment_by_token,
    reschedule_appointment_by_token,
)
from app.db import get_session
from app.rate_limit import client_ip, limiter
from app.schemas import (
    AppointmentCreate,
    AppointmentCreated,
    AppointmentPublic,
    AppointmentReschedule,
)

router = APIRouter(tags=["appointments"])

CancelTokenPath = Annotated[str, Path(min_length=20, max_length=64)]


@router.post("/appointments", response_model=AppointmentCreated, status_code=201)
async def post_appointment(
    request: Request,
    body: AppointmentCreate,
    session: AsyncSession = Depends(get_session),
) -> AppointmentCreated:
    limiter.hit(f"book:{client_ip(request)}", limit=20, window_seconds=60)
    return await create_appointment(session, body)


@router.get(
    "/appointments/manage/{cancel_token}",
    response_model=AppointmentCreated,
)
async def manage_appointment(
    cancel_token: CancelTokenPath,
    session: AsyncSession = Depends(get_session),
) -> AppointmentCreated:
    return await get_appointment_by_token(session, cancel_token)


@router.post(
    "/appointments/manage/{cancel_token}/cancel",
    response_model=AppointmentPublic,
)
async def cancel_appointment(
    request: Request,
    cancel_token: CancelTokenPath,
    session: AsyncSession = Depends(get_session),
) -> AppointmentPublic:
    limiter.hit(f"manage:{client_ip(request)}", limit=30, window_seconds=60)
    return await cancel_appointment_by_token(session, cancel_token)


@router.post(
    "/appointments/manage/{cancel_token}/reschedule",
    response_model=AppointmentCreated,
)
async def reschedule_appointment(
    request: Request,
    cancel_token: CancelTokenPath,
    body: AppointmentReschedule,
    session: AsyncSession = Depends(get_session),
) -> AppointmentCreated:
    limiter.hit(f"manage:{client_ip(request)}", limit=30, window_seconds=60)
    return await reschedule_appointment_by_token(session, cancel_token, body)
