"""Transactional mail via SMTP (Mailpit locally, Resend/SMTP in production)."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.config import get_settings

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


def _build_message(payload: AppointmentMailPayload, from_addr: str) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"Cita confirmada — {payload.business_name}"
    msg["From"] = from_addr
    msg["To"] = payload.to_email
    msg.set_content(
        "\n".join(
            [
                f"Hola {payload.client_name},",
                "",
                f"Tu cita en {payload.business_name} está confirmada.",
                f"Servicio: {payload.service_name}",
                f"Profesional: {payload.staff_name}",
                f"Fecha y hora: {payload.start_local}",
                "",
                "Para ver o cancelar tu cita:",
                payload.manage_url,
                "",
                "Gracias.",
            ]
        )
    )
    return msg


def _send_smtp(payload: AppointmentMailPayload) -> None:
    settings = get_settings()
    message = _build_message(payload, settings.smtp_from)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.send_message(message)
    logger.info(
        "confirmacion_cita_enviada to=%s business=%s service=%s start=%s",
        payload.to_email,
        payload.business_name,
        payload.service_name,
        payload.start_local,
    )


async def send_appointment_confirmation(payload: AppointmentMailPayload) -> None:
    """Send confirmation; failures are logged so booking still succeeds."""
    try:
        await asyncio.to_thread(_send_smtp, payload)
    except OSError:
        logger.exception(
            "fallo_envio_correo to=%s business=%s",
            payload.to_email,
            payload.business_name,
        )
