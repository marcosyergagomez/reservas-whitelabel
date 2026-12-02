"""Application settings loaded from environment."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    admin_password: str = "cambia-esta-clave"
    jwt_secret: str = "cambia-este-secreto-jwt"
    jwt_expire_hours: int = 12
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "noreply@citas.local"
    public_base_url: str = "http://localhost:5173"
    slot_step_minutes: int = 15


@lru_cache
def get_settings() -> Settings:
    return Settings()
