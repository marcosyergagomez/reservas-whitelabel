"""Cancellation rules: token manage + outside cancellation_limit_hours."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest
from httpx import AsyncClient

from tests.helpers import madrid_to_utc, next_weekday


@pytest.mark.asyncio
async def test_cancel_outside_limit_returns_409(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=2)
    start = madrid_to_utc(day, 12, 0)

    created = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": "Pilar Núñez",
            "client_email": "pilar.nunez@email.es",
            "client_phone": "+34 688 111 222",
        },
    )
    assert created.status_code == 201, created.text
    token = created.json()["cancel_token"]

    # 11h before start with limit=12 → outside window.
    frozen = start - timedelta(hours=11)
    with patch("app.timeutil.utc_now", return_value=frozen):
        with patch("app.appointments.utc_now", return_value=frozen):
            response = await client.post(f"/api/appointments/manage/{token}/cancel")

    assert response.status_code == 409
    assert "antelación" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_cancel_within_limit_succeeds(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=3)
    start = madrid_to_utc(day, 18, 0)

    created = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": "Óscar Vidal",
            "client_email": "oscar.vidal@email.es",
            "client_phone": "+34 688 333 444",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    token = body["cancel_token"]

    frozen = start - timedelta(hours=24)
    with patch("app.timeutil.utc_now", return_value=frozen):
        with patch("app.appointments.utc_now", return_value=frozen):
            response = await client.post(f"/api/appointments/manage/{token}/cancel")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"
    assert "cancel_token" not in response.json()


@pytest.mark.asyncio
async def test_manage_returns_appointment(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=4)
    start = madrid_to_utc(day, 10, 0)

    created = await client.post(
        "/api/appointments",
        json={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "start_at": start.isoformat(),
            "client_name": "Beatriz Soler",
            "client_email": "beatriz.soler@email.es",
            "client_phone": "+34 688 555 666",
        },
    )
    assert created.status_code == 201
    token = created.json()["cancel_token"]

    managed = await client.get(f"/api/appointments/manage/{token}")
    assert managed.status_code == 200
    assert managed.json()["client_name"] == "Beatriz Soler"
    assert managed.json()["timezone"] == "Europe/Madrid"
