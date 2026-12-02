"""TIMESTAMPTZ stored in UTC; API projects with business timezone."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Appointment
from tests.helpers import MADRID, madrid_to_utc, next_weekday


@pytest.mark.asyncio
async def test_appointment_persisted_as_utc(
    client: AsyncClient,
    session: AsyncSession,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=0)
    start = madrid_to_utc(day, 9, 30)

    response = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": "Isabel Romero",
            "client_email": "isabel.romero@email.es",
            "client_phone": "+34 644 555 666",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["timezone"] == "Europe/Madrid"

    returned = datetime.fromisoformat(body["start_at"])
    assert returned.astimezone(UTC) == start

    row = (
        await session.execute(select(Appointment).where(Appointment.id == body["id"]))
    ).scalar_one()
    stored = row.start_at
    if stored.tzinfo is None:
        stored = stored.replace(tzinfo=UTC)
    assert stored.astimezone(UTC) == start
    assert stored.astimezone(MADRID).hour == 9
    assert stored.astimezone(MADRID).minute == 30
    assert row.occupy_end_at == row.end_at + timedelta(minutes=10)


@pytest.mark.asyncio
async def test_config_exposes_europe_madrid(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    response = await client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert data["timezone"] == "Europe/Madrid"
    assert data["business_name"] == "Clínica Fisioterapia Centro"
    assert data["niche_label_staff"] == "Especialista"
    assert data["niche_label_service"] == "Tratamiento"


@pytest.mark.asyncio
async def test_naive_start_at_rejected(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=0)
    naive = f"{day.isoformat()}T10:00:00"

    response = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": naive,
            "client_name": "Nuria Salas",
            "client_email": "nuria.salas@email.es",
            "client_phone": "+34 677 888 999",
        },
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, str)
    assert "zona horaria" in detail.lower()


@pytest.mark.asyncio
async def test_start_at_with_microseconds_still_books(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=1)
    start = madrid_to_utc(day, 16, 0).replace(microsecond=123456)

    response = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": "Diego Rueda",
            "client_email": "diego.rueda@email.es",
            "client_phone": "+34 677 000 111",
        },
    )
    assert response.status_code == 201, response.text
    booked = datetime.fromisoformat(response.json()["start_at"])
    assert booked.second == 0
    assert booked.microsecond == 0
