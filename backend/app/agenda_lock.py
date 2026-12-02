"""Transactional advisory locks so booking and blocks serialize per agenda."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def lock_agenda(session: AsyncSession, staff_id: UUID | None) -> None:
    """
    Serialize writes that affect availability for a staff member.

    Always take the business-wide lock first so global blocks and per-staff
    bookings cannot interleave unsafely. Then lock the staff key when known.
    """
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": "staff-agenda:global"},
    )
    if staff_id is not None:
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"staff-agenda:{staff_id}"},
        )
