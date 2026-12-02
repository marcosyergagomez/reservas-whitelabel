"""Application settings loaded from environment."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_ADMIN = "cambia-esta-clave-local"
_DEFAULT_JWT = "cambia-este-secreto-jwt-min-32-chars"


class Settings(BaseSettings):
    """Runtime configuration. Secrets stay in env / .env, never in the repo."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+asyncpg://reservas:reservas@localhost:5432/reservas"
    )
    demo_mode: bool = False
    admin_password: str = Field(default=_DEFAULT_ADMIN)
    jwt_secret: str = Field(default=_DEFAULT_JWT)
    jwt_expire_hours: int = Field(default=12, ge=1, le=168)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "noreply@citas.local"
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False
    public_base_url: str = "http://localhost:5173"
    slot_step_minutes: int = Field(default=15, ge=5, le=60)
    # Comma-separated. Empty = same-origin only (no CORS headers needed).
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @field_validator("admin_password")
    @classmethod
    def admin_password_min_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("ADMIN_PASSWORD debe tener al menos 8 caracteres.")
        return value

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_min_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 bytes.")
        return value

    @model_validator(mode="after")
    def reject_placeholder_secrets_outside_demo(self) -> Settings:
        if self.demo_mode:
            return self
        if self.admin_password == _DEFAULT_ADMIN or self.jwt_secret == _DEFAULT_JWT:
            raise ValueError(
                "Con DEMO_MODE=false debes definir ADMIN_PASSWORD y JWT_SECRET "
                "distintos de los placeholders del ejemplo."
            )
        if self.smtp_user and not self.smtp_starttls:
            raise ValueError(
                "Con SMTP_USER definido debes activar SMTP_STARTTLS=true."
            )
        return self

    def cors_origin_list(self) -> list[str]:
        return [part.strip() for part in self.cors_origins.split(",") if part.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
