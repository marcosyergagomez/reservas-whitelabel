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


def _sanitize_header(value: str) -> str:
    """Strip CR/LF to prevent SMTP header injection."""
    return value.replace("\r", " ").replace("\n", " ").strip()


def _build_message(payload: AppointmentMailPayload, from_addr: str) -> EmailMessage:
    business = _sanitize_header(payload.business_name)
    msg = EmailMessage()
    msg["Subject"] = _sanitize_header(f"Cita confirmada — {business}")
    msg["From"] = _sanitize_header(from_addr)
    msg["To"] = _sanitize_header(payload.to_email)
    msg.set_content(
        "\n".join(
            [
                f"Hola {_sanitize_header(payload.client_name)},",
                "",
                f"Tu cita en {business} está confirmada.",
                f"Servicio: {_sanitize_header(payload.service_name)}",
                f"Profesional: {_sanitize_header(payload.staff_name)}",
                f"Fecha y hora: {_sanitize_header(payload.start_local)}",
                "",
                "Para ver, cancelar o cambiar la hora de tu cita:",
                _sanitize_header(payload.manage_url),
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
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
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
    except (OSError, smtplib.SMTPException):
        logger.exception(
            "fallo_envio_correo to=%s business=%s",
            payload.to_email,
            payload.business_name,
        )
