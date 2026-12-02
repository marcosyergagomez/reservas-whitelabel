"""Admin auth rules: password login and demo-login gated by DEMO_MODE."""

from __future__ import annotations

import os

import pytest
from httpx import AsyncClient

from app.config import get_settings


@pytest.mark.asyncio
async def test_login_rejects_wrong_password(client: AsyncClient) -> None:
    response = await client.post("/api/admin/login", json={"password": "incorrecta"})
    assert response.status_code == 401
    assert "Contraseña" in response.json()["detail"]


@pytest.mark.asyncio
async def test_login_and_protected_route(client: AsyncClient) -> None:
    password = get_settings().admin_password
    login = await client.post("/api/admin/login", json={"password": password})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    denied = await client.get(
        "/api/admin/appointments",
        params={"from": "2026-05-04T00:00:00Z", "to": "2026-05-05T00:00:00Z"},
    )
    assert denied.status_code == 401

    ok = await client.get(
        "/api/admin/appointments",
        params={"from": "2026-05-04T00:00:00Z", "to": "2026-05-05T00:00:00Z"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok.status_code == 200
    assert ok.json() == []


@pytest.mark.asyncio
async def test_demo_login_allowed_when_demo_mode(client: AsyncClient) -> None:
    assert get_settings().demo_mode is True
    response = await client.post("/api/admin/demo-login")
    assert response.status_code == 200
    assert response.json()["access_token"]


@pytest.mark.asyncio
async def test_demo_login_hidden_when_demo_mode_false(client: AsyncClient) -> None:
    os.environ["DEMO_MODE"] = "false"
    get_settings.cache_clear()
    try:
        response = await client.post("/api/admin/demo-login")
        assert response.status_code == 404
        assert "demo" in response.json()["detail"].lower()
    finally:
        os.environ["DEMO_MODE"] = "true"
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_config_exposes_demo_mode(client: AsyncClient) -> None:
    response = await client.get("/api/config")
    assert response.status_code == 200
    assert response.json()["demo_mode"] is True
