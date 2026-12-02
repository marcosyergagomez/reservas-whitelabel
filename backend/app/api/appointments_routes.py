"""Public appointment create / manage / cancel / reschedule."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.appointments import (
    AppointmentError,
    cancel_appointment_by_token,
    create_appointment,
    get_appointment_by_token,
    reschedule_appointment_by_token,
)
from app.db import get_session
from app.schemas import (
    AppointmentCreate,
    AppointmentCreated,
    AppointmentPublic,
    AppointmentReschedule,
)

router = APIRouter(tags=["appointments"])

CancelTokenPath = Annotated[str, Path(min_length=20, max_length=64)]


def _raise_appointment_error(exc: AppointmentError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/appointments", response_model=AppointmentCreated, status_code=201)
async def post_appointment(
    body: AppointmentCreate,
    session: AsyncSession = Depends(get_session),
) -> AppointmentCreated:
    try:
        return await create_appointment(session, body)
    except AppointmentError as exc:
        _raise_appointment_error(exc)
        raise  # pragma: no cover


@router.get(
    "/appointments/manage/{cancel_token}",
    response_model=AppointmentCreated,
)
async def manage_appointment(
    cancel_token: CancelTokenPath,
    session: AsyncSession = Depends(get_session),
) -> AppointmentCreated:
    try:
        return await get_appointment_by_token(session, cancel_token)
    except AppointmentError as exc:
        _raise_appointment_error(exc)
        raise  # pragma: no cover


@router.post(
    "/appointments/manage/{cancel_token}/cancel",
    response_model=AppointmentPublic,
)
async def cancel_appointment(
    cancel_token: CancelTokenPath,
    session: AsyncSession = Depends(get_session),
) -> AppointmentPublic:
    try:
        return await cancel_appointment_by_token(session, cancel_token)
    except AppointmentError as exc:
        _raise_appointment_error(exc)
        raise  # pragma: no cover


@router.post(
    "/appointments/manage/{cancel_token}/reschedule",
    response_model=AppointmentCreated,
)
async def reschedule_appointment(
    cancel_token: CancelTokenPath,
    body: AppointmentReschedule,
    session: AsyncSession = Depends(get_session),
) -> AppointmentCreated:
    try:
        return await reschedule_appointment_by_token(session, cancel_token, body)
    except AppointmentError as exc:
        _raise_appointment_error(exc)
        raise  # pragma: no cover
