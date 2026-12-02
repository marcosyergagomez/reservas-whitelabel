"""Admin agenda: no cancel_token leakage, status transitions, blocks, schedules."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient

from app.config import get_settings
from app.models import AppointmentStatus
from app.timeutil import utc_now
from tests.helpers import madrid_to_utc, next_weekday


async def _admin_headers(client: AsyncClient) -> dict[str, str]:
    login = await client.post(
        "/api/admin/login",
        json={"password": get_settings().admin_password},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_admin_list_hides_cancel_token(
    client: AsyncClient,
    clinic: dict[str, Any],
) -> None:
    day = next_weekday()
    start = madrid_to_utc(day, 10, 0)
    created = await client.post(
        "/api/appointments",
        json={
            "service_id": str(clinic["service"].id),
            "staff_id": str(clinic["staff"].id),
            "start_at": start.isoformat().replace("+00:00", "Z"),
            "client_name": "Ana Ruiz",
            "client_email": "ana@example.com",
            "client_phone": "+34600111222",
        },
    )
    assert created.status_code == 201, created.text
    assert "cancel_token" in created.json()

    headers = await _admin_headers(client)
    day_start = datetime(day.year, day.month, day.day, tzinfo=ZoneInfo("Europe/Madrid"))
    day_end = day_start + timedelta(days=1)

    listed = await client.get(
        "/api/admin/appointments",
        params={"from": day_start.isoformat(), "to": day_end.isoformat()},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    rows = listed.json()
    assert len(rows) == 1
    assert "cancel_token" not in rows[0]
    assert rows[0]["client_name"] == "Ana Ruiz"


@pytest.mark.asyncio
async def test_admin_status_cancel_and_reject_reopen(
    client: AsyncClient,
    clinic: dict[str, Any],
) -> None:
    day = next_weekday()
    start = madrid_to_utc(day, 11, 0)
    created = await client.post(
        "/api/appointments",
        json={
            "service_id": str(clinic["service"].id),
            "staff_id": str(clinic["staff"].id),
            "start_at": start.isoformat().replace("+00:00", "Z"),
            "client_name": "Luis Pérez",
            "client_email": "luis@example.com",
            "client_phone": "+34600333444",
        },
    )
    assert created.status_code == 201, created.text
    appt_id = created.json()["id"]
    headers = await _admin_headers(client)

    cancelled = await client.patch(
        f"/api/admin/appointments/{appt_id}/status",
        json={"status": AppointmentStatus.cancelled.value},
        headers=headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    reopen = await client.patch(
        f"/api/admin/appointments/{appt_id}/status",
        json={"status": AppointmentStatus.confirmed.value},
        headers=headers,
    )
    assert reopen.status_code == 409


@pytest.mark.asyncio
async def test_admin_create_block_and_schedule_crud(
    client: AsyncClient,
    clinic: dict[str, Any],
) -> None:
    headers = await _admin_headers(client)
    staff_id = clinic["staff"].id
    assert isinstance(staff_id, UUID)

    start = utc_now() + timedelta(days=3)
    start = start.replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=2)
    block = await client.post(
        "/api/admin/blocks",
        json={
            "staff_id": str(staff_id),
            "start_at": start.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "end_at": end.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "reason": "Formación interna",
        },
        headers=headers,
    )
    assert block.status_code == 201, block.text
    assert block.json()["reason"] == "Formación interna"

    listed = await client.get(
        f"/api/admin/staff/{staff_id}/schedules",
        headers=headers,
    )
    assert listed.status_code == 200
    before = len(listed.json())

    created = await client.post(
        f"/api/admin/staff/{staff_id}/schedules",
        json={"day_of_week": 5, "start_time": "10:00:00", "end_time": "13:00:00"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    schedule_id = created.json()["id"]

    patched = await client.patch(
        f"/api/admin/schedules/{schedule_id}",
        json={"end_time": "14:00:00"},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["end_time"].startswith("14:00")

    after_list = await client.get(
        f"/api/admin/staff/{staff_id}/schedules",
        headers=headers,
    )
    assert len(after_list.json()) == before + 1

    deleted = await client.delete(
        f"/api/admin/schedules/{schedule_id}",
        headers=headers,
    )
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_admin_settings_and_service_update(
    client: AsyncClient,
    clinic: dict[str, Any],
) -> None:
    headers = await _admin_headers(client)
    settings = await client.patch(
        "/api/admin/settings",
        json={"business_name": "Clínica Fisioterapia Centro Demo"},
        headers=headers,
    )
    assert settings.status_code == 200
    assert settings.json()["business_name"] == "Clínica Fisioterapia Centro Demo"
    assert settings.json()["demo_mode"] is True

    bad_color = await client.patch(
        "/api/admin/settings",
        json={"primary_color": "red; } body { display:none"},
        headers=headers,
    )
    assert bad_color.status_code == 422

    ok_color = await client.patch(
        "/api/admin/settings",
        json={"primary_color": "#0f766e"},
        headers=headers,
    )
    assert ok_color.status_code == 200
    assert ok_color.json()["primary_color"] == "#0F766E"

    oversized = await client.get(
        "/api/admin/appointments",
        params={"from": "2020-01-01T00:00:00Z", "to": "2030-01-01T00:00:00Z"},
        headers=headers,
    )
    assert oversized.status_code == 422

    service_id = clinic["service"].id
    updated = await client.patch(
        f"/api/admin/services/{service_id}",
        json={"buffer_minutes": 15},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["buffer_minutes"] == 15


@pytest.mark.asyncio
async def test_service_buffer_change_that_overlaps_returns_409(
    client: AsyncClient,
    clinic: dict[str, Any],
) -> None:
    """Raising buffer until confirmed appointments collide must not 500."""
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday()
    first_start = madrid_to_utc(day, 10, 0)
    # Service is 50 min + 10 buffer → occupy ends 11:00. Second at 11:00 is OK.
    second_start = madrid_to_utc(day, 11, 0)

    for start, name, email in (
        (first_start, "Carmen López", "carmen@example.com"),
        (second_start, "Pedro Navarro", "pedro@example.com"),
    ):
        created = await client.post(
            "/api/appointments",
            json={
                "service_id": str(service.id),
                "staff_id": str(staff.id),
                "start_at": start.isoformat().replace("+00:00", "Z"),
                "client_name": name,
                "client_email": email,
                "client_phone": "+34600999888",
            },
        )
        assert created.status_code == 201, created.text

    headers = await _admin_headers(client)
    # Expanding buffer makes first occupy into the second confirmed slot.
    conflict = await client.patch(
        f"/api/admin/services/{service.id}",
        json={"buffer_minutes": 70},
        headers=headers,
    )
    assert conflict.status_code == 409, conflict.text
    assert "solapa" in conflict.json()["detail"].lower()
