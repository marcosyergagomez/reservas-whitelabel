"""min_advance_hours filters slots and rejects too-soon bookings."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient

from tests.helpers import MADRID, madrid_to_utc


@pytest.mark.asyncio
async def test_slots_respect_min_advance_hours(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]

    # Tuesday 08:30 Madrid → earliest bookable = 10:30.
    frozen_local = datetime(2030, 3, 5, 8, 30, tzinfo=MADRID)
    assert frozen_local.weekday() == 1
    day = frozen_local.date()
    frozen_utc = frozen_local.astimezone(ZoneInfo("UTC"))

    with patch("app.timeutil.utc_now", return_value=frozen_utc):
        with patch("app.availability.utc_now", return_value=frozen_utc):
            response = await client.get(
                "/api/availability",
                params={
                    "service_id": str(service.id),
                    "staff_id": str(staff.id),
                    "date": day.isoformat(),
                },
            )

    assert response.status_code == 200, response.text
    starts = [datetime.fromisoformat(s["start_at"]) for s in response.json()["slots"]]
    earliest = frozen_utc + timedelta(hours=2)
    assert starts
    assert all(s >= earliest for s in starts)
    assert madrid_to_utc(day, 9, 0) not in starts
    assert madrid_to_utc(day, 10, 30) in starts


@pytest.mark.asyncio
async def test_booking_inside_min_advance_rejected(
    client: AsyncClient,
    clinic: dict[str, object],
) -> None:
    service = clinic["service"]
    staff = clinic["staff"]
    day = datetime(2030, 3, 6, tzinfo=MADRID).date()  # Wednesday
    start = madrid_to_utc(day, 9, 0)
    frozen_utc = datetime(2030, 3, 6, 8, 0, tzinfo=MADRID).astimezone(ZoneInfo("UTC"))

    with patch("app.timeutil.utc_now", return_value=frozen_utc):
        with patch("app.availability.utc_now", return_value=frozen_utc):
            response = await client.post(
                "/api/appointments",
                json={
                    "service_id": str(service.id),
                    "staff_id": str(staff.id),
                    "start_at": start.isoformat(),
                    "client_name": "Raúl Campos",
                    "client_email": "raul.campos@email.es",
                    "client_phone": "+34 655 000 111",
                },
            )

    assert response.status_code == 409
