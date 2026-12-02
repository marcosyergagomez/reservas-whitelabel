"""Transactional mail stub for Day 1 — swap for SMTP/Resend without changing callers."""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppointmentMailPayload:
    to_email: str
    client_name: str
    business_name: str
    service_name: str
    staff_name: str
    start_local: str
    manage_url: str


async def send_appointment_confirmation(payload: AppointmentMailPayload) -> None:
    """Day 1: log only. Day 2 wires Mailpit / Resend."""
    logger.info(
        "confirmacion_cita to=%s business=%s service=%s start=%s",
        payload.to_email,
        payload.business_name,
        payload.service_name,
        payload.start_local,
    )
    # Intentionally omit cancel_token / manage_url from logs (AGENTS.md).
