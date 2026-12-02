"""Reschedule-by-token rules: plazo, solape, token, estado."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from httpx import AsyncClient

from tests.helpers import madrid_to_utc, next_weekday


async def _book(
    client: AsyncClient,
    clinic: dict[str, object],
    *,
    day_weekday: int,
    hour: int,
    minute: int = 0,
    name: str = "Cliente Reschedule",
    email: str = "reschedule@email.es",
) -> dict[str, object]:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=day_weekday)
    start = madrid_to_utc(day, hour, minute)
    created = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": name,
            "client_email": email,
            "client_phone": "+34 600 111 222",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    return {"body": body, "start": start, "day": day, "staff": staff, "service": service}


@pytest.mark.asyncio
async def test_reschedule_within_limit_succeeds(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    booked = await _book(client, clinic, day_weekday=1, hour=10, name="Ana Ruiz")
    token = booked["body"]["cancel_token"]
    new_start = madrid_to_utc(booked["day"], 16, 0)
    frozen = booked["start"] - timedelta(hours=24)

    with patch("app.timeutil.utc_now", return_value=frozen):
        with patch("app.appointments.utc_now", return_value=frozen):
            response = await client.post(
                f"/api/appointments/manage/{token}/reschedule",
                json={
                    "start_at": new_start.isoformat(),
                    "staff_id": str(booked["staff"].id),
                },
            )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "confirmed"
    assert data["cancel_token"] == token
    assert data["id"] == booked["body"]["id"]
    got_start = datetime.fromisoformat(data["start_at"].replace("Z", "+00:00"))
    assert got_start == new_start


@pytest.mark.asyncio
async def test_reschedule_outside_limit_returns_409(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    booked = await _book(
        client,
        clinic,
        day_weekday=2,
        hour=12,
        name="Pilar Fuera",
        email="pilar.fuera@email.es",
    )
    token = booked["body"]["cancel_token"]
    new_start = madrid_to_utc(booked["day"], 16, 0)
    frozen = booked["start"] - timedelta(hours=11)

    with patch("app.timeutil.utc_now", return_value=frozen):
        with patch("app.appointments.utc_now", return_value=frozen):
            response = await client.post(
                f"/api/appointments/manage/{token}/reschedule",
                json={
                    "start_at": new_start.isoformat(),
                    "staff_id": str(booked["staff"].id),
                },
            )

    assert response.status_code == 409
    assert "antelación" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reschedule_overlap_returns_409(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    first = await _book(
        client,
        clinic,
        day_weekday=3,
        hour=10,
        name="Primera Cita",
        email="primera@email.es",
    )
    second = await _book(
        client,
        clinic,
        day_weekday=3,
        hour=16,
        name="Segunda Cita",
        email="segunda@email.es",
    )
    token = first["body"]["cancel_token"]
    frozen = first["start"] - timedelta(hours=24)

    with patch("app.timeutil.utc_now", return_value=frozen):
        with patch("app.appointments.utc_now", return_value=frozen):
            response = await client.post(
                f"/api/appointments/manage/{token}/reschedule",
                json={
                    "start_at": second["start"].isoformat(),
                    "staff_id": str(first["staff"].id),
                },
            )

    assert response.status_code == 409
    detail = response.json()["detail"].lower()
    assert "disponible" in detail or "reservado" in detail


@pytest.mark.asyncio
async def test_reschedule_unknown_token_returns_404(
    client: AsyncClient,
) -> None:
    fake = "a" * 32
    response = await client.post(
        f"/api/appointments/manage/{fake}/reschedule",
        json={
            "start_at": "2030-06-01T10:00:00+02:00",
            "staff_id": None,
        },
    )
    assert response.status_code == 404
    assert "encontramos" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reschedule_cancelled_returns_409(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    booked = await _book(
        client,
        clinic,
        day_weekday=4,
        hour=10,
        name="Ya Cancelada",
        email="cancelada@email.es",
    )
    token = booked["body"]["cancel_token"]
    frozen = booked["start"] - timedelta(hours=24)

    with patch("app.timeutil.utc_now", return_value=frozen):
        with patch("app.appointments.utc_now", return_value=frozen):
            cancelled = await client.post(f"/api/appointments/manage/{token}/cancel")
            assert cancelled.status_code == 200, cancelled.text
            response = await client.post(
                f"/api/appointments/manage/{token}/reschedule",
                json={
                    "start_at": madrid_to_utc(booked["day"], 16, 0).isoformat(),
                    "staff_id": str(booked["staff"].id),
                },
            )

    assert response.status_code == 409
    assert "reprogramar" in response.json()["detail"].lower()
