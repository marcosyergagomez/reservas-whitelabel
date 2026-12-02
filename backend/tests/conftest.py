"""Pytest fixtures: real PostgreSQL (gist exclusion requires it)."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncGenerator
from datetime import time

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Must set before importing app modules that cache settings.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://reservas:reservas@localhost:5432/reservas_test",
)
os.environ["DEMO_MODE"] = "true"
os.environ.setdefault("SLOT_STEP_MINUTES", "15")
os.environ.setdefault("ADMIN_PASSWORD", "test-admin-password")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-not-for-prod-32b!")

from app.config import get_settings  # noqa: E402
from app.db import Base, get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    BusinessSettings,
    Service,
    Staff,
    StaffService,
    WeeklySchedule,
)

get_settings.cache_clear()
TEST_DATABASE_URL = get_settings().database_url


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with eng.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            text(
                """
                ALTER TABLE appointments
                DROP CONSTRAINT IF EXISTS no_overlapping_confirmed_appointments
                """
            )
        )
        await conn.execute(
            text(
                """
                ALTER TABLE appointments
                ADD CONSTRAINT no_overlapping_confirmed_appointments
                EXCLUDE USING gist (
                  staff_id WITH =,
                  tstzrange(start_at, occupy_end_at) WITH &&
                )
                WHERE (status = 'confirmed')
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_appointments_staff_confirmed_start
                ON appointments (staff_id, start_at)
                WHERE status = 'confirmed'
                """
            )
        )
        await conn.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS uq_business_settings_singleton
                ON business_settings ((true))
                """
            )
        )
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with session_factory() as sess:
        # Clean tables between tests while keeping schema + exclusion.
        for table in (
            "appointments",
            "schedule_blocks",
            "weekly_schedules",
            "staff_services",
            "staff",
            "services",
            "business_settings",
        ):
            await sess.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
        await sess.commit()
        yield sess
        await sess.rollback()


@pytest_asyncio.fixture
async def clinic(session: AsyncSession) -> dict[str, object]:
    """Minimal realistic clinic used by rule tests."""
    biz = BusinessSettings(
        id=1,
        business_name="Clínica Fisioterapia Centro",
        primary_color="#0F766E",
        logo_url=None,
        timezone="Europe/Madrid",
        min_advance_hours=2,
        max_advance_days=30,
        cancellation_limit_hours=12,
        niche_labels={"staff": "Especialista", "service": "Tratamiento"},
        contact_phone="+34 910 555 220",
        address="Calle Mayor 14, Madrid",
    )
    service = Service(
        id=uuid.uuid4(),
        name="Sesión de fisioterapia",
        description="Tratamiento de 50 minutos",
        duration_minutes=50,
        buffer_minutes=10,
        price_cents=4000,
        is_active=True,
    )
    staff = Staff(
        id=uuid.uuid4(),
        name="Laura Méndez",
        role_title="Fisioterapeuta",
        email="laura@fisio-centro.es",
        is_active=True,
    )
    session.add_all([biz, service, staff])
    session.add(StaffService(staff_id=staff.id, service_id=service.id))

    # Split shift Mon-Fri: 09:00-14:00 and 16:00-20:00 Madrid.
    for day in range(5):
        session.add(
            WeeklySchedule(
                id=uuid.uuid4(),
                staff_id=staff.id,
                day_of_week=day,
                start_time=time(9, 0),
                end_time=time(14, 0),
            )
        )
        session.add(
            WeeklySchedule(
                id=uuid.uuid4(),
                staff_id=staff.id,
                day_of_week=day,
                start_time=time(16, 0),
                end_time=time(20, 0),
            )
        )
    await session.commit()
    return {"biz": biz, "service": service, "staff": staff}


@pytest_asyncio.fixture
async def client(
    session: AsyncSession,
    clinic: dict[str, object],
) -> AsyncGenerator[AsyncClient, None]:
    async def _override() -> AsyncGenerator[AsyncSession, None]:
        yield session

    app.dependency_overrides[get_session] = _override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
