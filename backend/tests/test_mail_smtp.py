"""SMTP auth / STARTTLS wiring (no real network)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.config import get_settings
from app.mail import AppointmentMailPayload, _send_smtp


def _payload() -> AppointmentMailPayload:
    return AppointmentMailPayload(
        to_email="cliente@example.com",
        client_name="Cliente Demo",
        business_name="Clínica Fisioterapia Centro",
        service_name="Fisioterapia",
        staff_name="Laura",
        start_local="2026-04-01 10:00",
        manage_url="https://example.com/cita/token",
    )


def test_send_smtp_without_auth_skips_login(monkeypatch) -> None:
    monkeypatch.setenv("SMTP_USER", "")
    monkeypatch.setenv("SMTP_PASSWORD", "")
    monkeypatch.setenv("SMTP_STARTTLS", "false")
    get_settings.cache_clear()

    smtp_instance = MagicMock()
    smtp_cm = MagicMock()
    smtp_cm.__enter__.return_value = smtp_instance
    smtp_cm.__exit__.return_value = False

    with patch("app.mail.smtplib.SMTP", return_value=smtp_cm) as smtp_cls:
        _send_smtp(_payload())

    smtp_cls.assert_called_once()
    smtp_instance.starttls.assert_not_called()
    smtp_instance.login.assert_not_called()
    smtp_instance.send_message.assert_called_once()
    get_settings.cache_clear()


def test_send_smtp_with_auth_and_starttls(monkeypatch) -> None:
    monkeypatch.setenv("SMTP_USER", "resend-user")
    monkeypatch.setenv("SMTP_PASSWORD", "resend-pass")
    monkeypatch.setenv("SMTP_STARTTLS", "true")
    get_settings.cache_clear()

    smtp_instance = MagicMock()
    smtp_cm = MagicMock()
    smtp_cm.__enter__.return_value = smtp_instance
    smtp_cm.__exit__.return_value = False

    with patch("app.mail.smtplib.SMTP", return_value=smtp_cm):
        _send_smtp(_payload())

    smtp_instance.starttls.assert_called_once()
    smtp_instance.login.assert_called_once_with("resend-user", "resend-pass")
    smtp_instance.send_message.assert_called_once()
    get_settings.cache_clear()
