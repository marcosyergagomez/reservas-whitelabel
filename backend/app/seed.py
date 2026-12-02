"""Seed a realistic physiotherapy clinic (demo niche). Run: python -m app.seed"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, text

from app.db import SessionLocal, engine
from app.models import (
    Appointment,
    BusinessSettings,
    ScheduleBlock,
    Service,
    Staff,
    StaffService,
    WeeklySchedule,
)

TZ = ZoneInfo("Europe/Madrid")

# Stable UUIDs so demos / docs can reference them if needed.
SERVICE_IDS = {
    "valoracion": uuid.UUID("a1111111-1111-4111-8111-111111111101"),
    "fisioterapia": uuid.UUID("a1111111-1111-4111-8111-111111111102"),
    "readaptacion": uuid.UUID("a1111111-1111-4111-8111-111111111103"),
    "pilates": uuid.UUID("a1111111-1111-4111-8111-111111111104"),
}
STAFF_IDS = {
    "laura": uuid.UUID("b2222222-2222-4222-8222-222222222201"),
    "miguel": uuid.UUID("b2222222-2222-4222-8222-222222222202"),
    "ana": uuid.UUID("b2222222-2222-4222-8222-222222222203"),
}


def _weekday_windows(
    staff_id: uuid.UUID,
    days: list[int],
    windows: list[tuple[time, time]],
) -> list[WeeklySchedule]:
    rows: list[WeeklySchedule] = []
    for day in days:
        for start, end in windows:
            rows.append(
                WeeklySchedule(
                    id=uuid.uuid4(),
                    staff_id=staff_id,
                    day_of_week=day,
                    start_time=start,
                    end_time=end,
                )
            )
    return rows


async def clear_data() -> None:
    async with SessionLocal() as session:
        await session.execute(delete(Appointment))
        await session.execute(delete(ScheduleBlock))
        await session.execute(delete(WeeklySchedule))
        await session.execute(delete(StaffService))
        await session.execute(delete(Staff))
        await session.execute(delete(Service))
        await session.execute(delete(BusinessSettings))
        await session.commit()


async def seed() -> None:
    await clear_data()

    async with SessionLocal() as session:
        session.add(
            BusinessSettings(
                id=1,
                business_name="Clínica Fisioterapia Centro",
                primary_color="#0F766E",
                logo_url="/assets/logo.svg",
                timezone="Europe/Madrid",
                min_advance_hours=2,
                max_advance_days=30,
                cancellation_limit_hours=12,
                niche_labels={"staff": "Especialista", "service": "Tratamiento"},
                contact_phone="+34 910 555 220",
                address="Calle Mayor 14, 28013 Madrid",
            )
        )

        services = [
            Service(
                id=SERVICE_IDS["valoracion"],
                name="Valoración inicial",
                description="Historia clínica, exploración y plan de tratamiento.",
                duration_minutes=45,
                buffer_minutes=15,
                price_cents=4500,
                is_active=True,
            ),
            Service(
                id=SERVICE_IDS["fisioterapia"],
                name="Sesión de fisioterapia",
                description="Tratamiento manual y ejercicio terapéutico guiado.",
                duration_minutes=50,
                buffer_minutes=10,
                price_cents=4000,
                is_active=True,
            ),
            Service(
                id=SERVICE_IDS["readaptacion"],
                name="Readaptación deportiva",
                description="Progresión de carga tras lesión musculo-esquelética.",
                duration_minutes=60,
                buffer_minutes=15,
                price_cents=5500,
                is_active=True,
            ),
            Service(
                id=SERVICE_IDS["pilates"],
                name="Pilates terapéutico (individual)",
                description="Control motor y estabilidad lumbar/cervical.",
                duration_minutes=55,
                buffer_minutes=5,
                price_cents=3800,
                is_active=True,
            ),
        ]
        session.add_all(services)

        laura = Staff(
            id=STAFF_IDS["laura"],
            name="Laura Méndez",
            role_title="Fisioterapeuta colegiada",
            email="laura.mendez@fisio-centro.es",
            is_active=True,
        )
        miguel = Staff(
            id=STAFF_IDS["miguel"],
            name="Miguel Ortega",
            role_title="Fisioterapeuta / readaptador",
            email="miguel.ortega@fisio-centro.es",
            is_active=True,
        )
        ana = Staff(
            id=STAFF_IDS["ana"],
            name="Ana Ruiz",
            role_title="Especialista en suelo pélvico y pilates",
            email="ana.ruiz@fisio-centro.es",
            is_active=True,
        )
        session.add_all([laura, miguel, ana])

        links = [
            StaffService(staff_id=laura.id, service_id=SERVICE_IDS["valoracion"]),
            StaffService(staff_id=laura.id, service_id=SERVICE_IDS["fisioterapia"]),
            StaffService(staff_id=miguel.id, service_id=SERVICE_IDS["valoracion"]),
            StaffService(staff_id=miguel.id, service_id=SERVICE_IDS["fisioterapia"]),
            StaffService(staff_id=miguel.id, service_id=SERVICE_IDS["readaptacion"]),
            StaffService(staff_id=ana.id, service_id=SERVICE_IDS["fisioterapia"]),
            StaffService(staff_id=ana.id, service_id=SERVICE_IDS["pilates"]),
        ]
        session.add_all(links)

        # Split shifts: morning + afternoon (lunch break).
        morning = (time(9, 0), time(14, 0))
        afternoon = (time(16, 0), time(20, 0))
        weekdays = [0, 1, 2, 3, 4]  # Mon-Fri
        saturday_morning = [5]

        session.add_all(_weekday_windows(laura.id, weekdays, [morning, afternoon]))
        session.add_all(_weekday_windows(miguel.id, weekdays, [morning, afternoon]))
        session.add_all(_weekday_windows(ana.id, weekdays, [morning, afternoon]))
        session.add_all(_weekday_windows(laura.id, saturday_morning, [(time(9, 0), time(13, 0))]))
        session.add_all(_weekday_windows(miguel.id, saturday_morning, [(time(9, 0), time(13, 0))]))

        # Next public holiday-style block closing the whole clinic (staff_id NULL).
        today = datetime.now(TZ).date()
        # Pick a Friday ~2 weeks ahead if possible, else today+14.
        block_day = today + timedelta(days=14)
        while block_day.weekday() != 4:  # Friday
            block_day += timedelta(days=1)
        block_start = datetime(block_day.year, block_day.month, block_day.day, 0, 0, tzinfo=TZ)
        block_end = block_start + timedelta(days=1)
        session.add(
            ScheduleBlock(
                id=uuid.uuid4(),
                staff_id=None,
                start_at=block_start.astimezone(ZoneInfo("UTC")),
                end_at=block_end.astimezone(ZoneInfo("UTC")),
                reason="Festivo local — clínica cerrada",
            )
        )

        # Personal leave for Miguel one morning.
        leave_day = today + timedelta(days=10)
        while leave_day.weekday() > 4:
            leave_day += timedelta(days=1)
        leave_start = datetime(
            leave_day.year, leave_day.month, leave_day.day, 9, 0, tzinfo=TZ
        )
        leave_end = datetime(
            leave_day.year, leave_day.month, leave_day.day, 14, 0, tzinfo=TZ
        )
        session.add(
            ScheduleBlock(
                id=uuid.uuid4(),
                staff_id=miguel.id,
                start_at=leave_start.astimezone(ZoneInfo("UTC")),
                end_at=leave_end.astimezone(ZoneInfo("UTC")),
                reason="Formación clínica",
            )
        )

        await session.commit()

    async with SessionLocal() as session:
        count_services = (
            await session.execute(select(Service))
        ).scalars().all()
        count_staff = (await session.execute(select(Staff))).scalars().all()
        print(
            f"Seed OK: {len(count_staff)} especialistas, "
            f"{len(count_services)} tratamientos "
            f"(Clínica Fisioterapia Centro)."
        )


async def main() -> None:
    # Ensure DB is reachable before seeding.
    async with engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
    await seed()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
