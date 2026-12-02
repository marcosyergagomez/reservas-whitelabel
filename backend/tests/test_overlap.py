"""Overlapping confirmed appointments must yield 409 (PostgreSQL EXCLUDE)."""

from __future__ import annotations

import secrets
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Appointment, AppointmentStatus
from tests.helpers import madrid_to_utc, next_weekday


def _appt(
    *,
    service_id: object,
    staff_id: object,
    start,
    duration: int = 50,
    buffer: int = 10,
    status: AppointmentStatus = AppointmentStatus.confirmed,
    name: str = "Cliente",
    email: str = "cliente@email.es",
    phone: str = "+34 600 000 000",
) -> Appointment:
    end = start + timedelta(minutes=duration)
    return Appointment(
        service_id=service_id,
        staff_id=staff_id,
        client_name=name,
        client_email=email,
        client_phone=phone,
        start_at=start,
        end_at=end,
        occupy_end_at=end + timedelta(minutes=buffer),
        status=status,
        cancel_token=secrets.token_urlsafe(32),
    )


@pytest.mark.asyncio
async def test_overlapping_confirmed_rejected_by_postgres(
    session: AsyncSession,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday()
    start = madrid_to_utc(day, 10, 0)

    session.add(
        _appt(
            service_id=service.id,
            staff_id=staff.id,
            start=start,
            name="Carmen López",
            email="carmen.lopez@email.es",
            phone="+34 600 111 222",
        )
    )
    await session.commit()

    session.add(
        _appt(
            service_id=service.id,
            staff_id=staff.id,
            start=start + timedelta(minutes=20),
            name="Pedro Navarro",
            email="pedro.navarro@email.es",
            phone="+34 600 333 444",
        )
    )
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()


@pytest.mark.asyncio
async def test_buffer_window_rejected_by_postgres(
    session: AsyncSession,
    clinic: dict[str, object],
) -> None:
    """Adjacent service times that invade the buffer must hit EXCLUDE gist."""
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday()
    start = madrid_to_utc(day, 10, 0)

    session.add(
        _appt(
            service_id=service.id,
            staff_id=staff.id,
            start=start,
            name="Carmen López",
            email="carmen.lopez@email.es",
            phone="+34 600 111 222",
        )
    )
    await session.commit()

    # 10:50 starts exactly when service ends, but still inside 10-min buffer.
    session.add(
        _appt(
            service_id=service.id,
            staff_id=staff.id,
            start=start + timedelta(minutes=50),
            name="Pedro Navarro",
            email="pedro.navarro@email.es",
            phone="+34 600 333 444",
        )
    )
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()


@pytest.mark.asyncio
async def test_api_overlap_returns_409(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday()
    start = madrid_to_utc(day, 11, 0)

    payload = {
        "service_id": str(service.id),
        "staff_id": str(staff.id),
        "start_at": start.isoformat(),
        "client_name": "Elena Vargas",
        "client_email": "elena.vargas@email.es",
        "client_phone": "+34 611 222 333",
    }
    first = await client.post("/api/appointments", json=payload)
    assert first.status_code == 201, first.text

    second = await client.post(
        "/api/appointments",
        json={
            **payload,
            "client_name": "Jorge Martín",
            "client_email": "jorge.martin@email.es",
            "client_phone": "+34 611 444 555",
        },
    )
    assert second.status_code == 409
    detail = second.json()["detail"].lower()
    assert "disponible" in detail or "reservado" in detail


@pytest.mark.asyncio
async def test_cancelled_does_not_block_slot(
    session: AsyncSession,
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday()
    start = madrid_to_utc(day, 17, 0)

    session.add(
        _appt(
            service_id=service.id,
            staff_id=staff.id,
            start=start,
            status=AppointmentStatus.cancelled,
            name="Lucía Pérez",
            email="lucia.perez@email.es",
            phone="+34 622 111 000",
        )
    )
    await session.commit()

    response = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": "Hugo Serrano",
            "client_email": "hugo.serrano@email.es",
            "client_phone": "+34 622 999 888",
        },
    )
    assert response.status_code == 201, response.text
