"""Contracts added in the security/coherence hardening pass."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.main import app
from app.rate_limit import limiter
from app.schemas import SettingsUpdate, _safe_url


@pytest.mark.asyncio
async def test_admin_login_rate_limited(client: AsyncClient) -> None:
    limiter.reset()
    last = None
    for _ in range(6):
        last = await client.post("/api/admin/login", json={"password": "incorrecta-xxx"})
    assert last is not None
    assert last.status_code == 429
    assert "Demasiadas" in last.json()["detail"]


def test_safe_url_requires_http_or_relative_path() -> None:
    assert _safe_url("/assets/logo.svg") == "/assets/logo.svg"
    assert _safe_url("https://cdn.example.com/a.png") == "https://cdn.example.com/a.png"
    with pytest.raises(ValueError):
        _safe_url("javascript:alert(1)")
    with pytest.raises(ValueError):
        _safe_url("ftp://files.example.com/a.png")
    with pytest.raises(ValueError):
        _safe_url("not-a-url")


def test_timezone_must_be_iana() -> None:
    with pytest.raises(ValidationError):
        SettingsUpdate(timezone="Foo/Bar")
    ok = SettingsUpdate(timezone="Europe/Madrid")
    assert ok.timezone == "Europe/Madrid"


def test_openapi_gated_by_demo_mode() -> None:
    assert get_settings().demo_mode is True
    assert app.docs_url == "/docs"
    assert app.openapi_url == "/openapi.json"


def test_placeholders_rejected_outside_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("ADMIN_PASSWORD", "cambia-esta-clave-local")
    monkeypatch.setenv("JWT_SECRET", "cambia-este-secreto-jwt-min-32-chars")
    get_settings.cache_clear()
    with pytest.raises(ValidationError):
        Settings()
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()


def test_client_ip_ignores_xff_from_untrusted_peer() -> None:
    from unittest.mock import MagicMock

    from app.rate_limit import client_ip

    request = MagicMock()
    request.client.host = "203.0.113.10"
    request.headers.get.return_value = "1.2.3.4"
    assert client_ip(request) == "203.0.113.10"

    request.client.host = "172.18.0.5"
    assert client_ip(request) == "1.2.3.4"
