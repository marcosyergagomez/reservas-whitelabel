"""Availability respects split shifts, buffers, blocks and slot grid."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Appointment, AppointmentStatus, ScheduleBlock
from tests.helpers import madrid_to_utc, next_weekday

MADRID = ZoneInfo("Europe/Madrid")


@pytest.mark.asyncio
async def test_split_shift_has_morning_and_afternoon_slots(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=1)  # Tuesday

    response = await client.get(
        "/api/availability",
        params={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "date": day.isoformat(),
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["timezone"] == "Europe/Madrid"
    starts = [datetime.fromisoformat(s["start_at"]) for s in body["slots"]]
    assert starts, "expected slots on a normal Tuesday"

    local_hours = [s.astimezone(MADRID).hour for s in starts]
    assert any(h < 14 for h in local_hours), "missing morning shift slots"
    assert any(h >= 16 for h in local_hours), "missing afternoon shift slots"
    for start in starts:
        local = start.astimezone(MADRID)
        assert not (14 <= local.hour < 16)


@pytest.mark.asyncio
async def test_buffer_blocks_adjacent_slot(
    session: AsyncSession,
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    """50+10 service: a booking at 10:00 occupies until 11:00; 10:45 must not appear."""
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=2)
    start = madrid_to_utc(day, 10, 0)
    end = start + timedelta(minutes=50)

    session.add(
        Appointment(
            service_id=service.id,
            staff_id=staff.id,
            client_name="Marta Gil",
            client_email="marta.gil@email.es",
            client_phone="+34 633 100 200",
            start_at=start,
            end_at=end,
            occupy_end_at=end + timedelta(minutes=10),
            status=AppointmentStatus.confirmed,
            cancel_token=secrets.token_urlsafe(32),
        )
    )
    await session.commit()

    response = await client.get(
        "/api/availability",
        params={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "date": day.isoformat(),
        },
    )
    assert response.status_code == 200
    starts = {datetime.fromisoformat(s["start_at"]) for s in response.json()["slots"]}
    assert start not in starts
    assert madrid_to_utc(day, 10, 45) not in starts
    assert madrid_to_utc(day, 11, 0) in starts


@pytest.mark.asyncio
async def test_business_block_closes_day(
    session: AsyncSession,
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=3)
    start_local = datetime(day.year, day.month, day.day, 0, 0, tzinfo=MADRID)
    end_local = start_local + timedelta(days=1)
    session.add(
        ScheduleBlock(
            id=uuid.uuid4(),
            staff_id=None,
            start_at=start_local.astimezone(UTC),
            end_at=end_local.astimezone(UTC),
            reason="Festivo",
        )
    )
    await session.commit()

    response = await client.get(
        "/api/availability",
        params={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "date": day.isoformat(),
        },
    )
    assert response.status_code == 200
    assert response.json()["slots"] == []


@pytest.mark.asyncio
async def test_slots_snap_to_grid_after_partial_block(
    session: AsyncSession,
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = next_weekday(weekday=0)
    block_start = madrid_to_utc(day, 9, 0)
    block_end = madrid_to_utc(day, 9, 7)
    session.add(
        ScheduleBlock(
            id=uuid.uuid4(),
            staff_id=staff.id,
            start_at=block_start,
            end_at=block_end,
            reason="Retraso sala",
        )
    )
    await session.commit()

    response = await client.get(
        "/api/availability",
        params={
            "service_id": str(service.id),
            "staff_id": str(staff.id),
            "date": day.isoformat(),
        },
    )
    assert response.status_code == 200
    starts = [datetime.fromisoformat(s["start_at"]) for s in response.json()["slots"]]
    assert starts
    for start in starts:
        local = start.astimezone(MADRID)
        assert local.minute % 15 == 0
        assert local.second == 0
    assert madrid_to_utc(day, 9, 7) not in starts
    assert madrid_to_utc(day, 9, 15) in starts
