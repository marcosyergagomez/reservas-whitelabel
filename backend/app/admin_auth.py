"""Admin session via JWT. Single shared password from env (one business instance)."""

from __future__ import annotations

import hmac
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)


def verify_admin_password(password: str, settings: Settings | None = None) -> bool:
    """Constant-time compare via digests so password length is not leaked by timing."""
    import hashlib

    cfg = settings or get_settings()
    expected = hashlib.sha256(cfg.admin_password.encode("utf-8")).digest()
    provided = hashlib.sha256(password.encode("utf-8")).digest()
    return hmac.compare_digest(provided, expected)


def create_admin_token(settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": "admin",
        "role": "admin",
        "iat": now,
        "exp": now + timedelta(hours=cfg.jwt_expire_hours),
    }
    return jwt.encode(payload, cfg.jwt_secret, algorithm="HS256")


def decode_admin_token(token: str, settings: Settings | None = None) -> dict[str, object]:
    cfg = settings or get_settings()
    try:
        data = jwt.decode(token, cfg.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Sesión no válida o caducada.") from exc
    if data.get("role") != "admin" or data.get("sub") != "admin":
        raise HTTPException(status_code=401, detail="Sesión no válida o caducada.")
    return data


async def require_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Se requiere autenticación de administrador.")
    decode_admin_token(credentials.credentials)
