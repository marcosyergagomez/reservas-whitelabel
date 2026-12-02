"""Public and admin API contracts (Pydantic v2)."""

from __future__ import annotations

import re
from datetime import date, datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import AppointmentStatus

_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
_PHONE = re.compile(r"^\+?[\d\s().-]{6,40}$")


def _safe_url(value: str | None) -> str | None:
    """Allow only relative paths or http(s) URLs (aligned with frontend branding)."""
    if value is None or value == "":
        return None
    stripped = value.strip()
    lowered = stripped.lower()
    if lowered.startswith(("javascript:", "data:", "vbscript:")):
        raise ValueError("URL no puede usar esquemas inseguros.")
    if not (
        stripped.startswith("/")
        or lowered.startswith("https://")
        or lowered.startswith("http://")
    ):
        raise ValueError("URL debe ser una ruta relativa (/…) o http(s).")
    return stripped



class ConfigResponse(BaseModel):
    business_name: str
    niche_label_staff: str
    niche_label_service: str
    primary_color: str
    logo_url: str | None
    timezone: str
    min_advance_hours: int
    max_advance_days: int
    cancellation_limit_hours: int
    contact_phone: str | None
    address: str | None
    demo_mode: bool


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    duration_minutes: int
    buffer_minutes: int
    price_cents: int


class StaffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    role_title: str
    avatar_url: str | None


class AvailabilitySlot(BaseModel):
    start_at: datetime
    end_at: datetime
    staff_id: UUID


class AvailabilityResponse(BaseModel):
    date: date
    timezone: str
    slots: list[AvailabilitySlot]


class AppointmentCreate(BaseModel):
    service_id: UUID
    staff_id: UUID | None = None
    start_at: datetime
    client_name: str = Field(min_length=2, max_length=200)
    client_email: EmailStr
    client_phone: str = Field(min_length=6, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("client_phone")
    @classmethod
    def phone_must_look_valid(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PHONE.fullmatch(cleaned) or not any(ch.isdigit() for ch in cleaned):
            raise ValueError("El teléfono no tiene un formato válido.")
        return cleaned

    @field_validator("start_at")
    @classmethod
    def start_at_must_be_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "start_at debe incluir zona horaria (offset o Z), no una fecha ingenua."
            )
        return value


class AppointmentReschedule(BaseModel):
    """New start (and optional staff) for manage-by-token reschedule."""

    start_at: datetime
    staff_id: UUID | None = None

    @field_validator("start_at")
    @classmethod
    def start_at_must_be_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "start_at debe incluir zona horaria (offset o Z), no una fecha ingenua."
            )
        return value


class AppointmentPublic(BaseModel):
    """Safe public view — never includes cancel_token in list endpoints."""

    id: UUID
    service_id: UUID
    service_name: str
    staff_id: UUID
    staff_name: str
    client_name: str
    client_email: EmailStr
    client_phone: str
    start_at: datetime
    end_at: datetime
    status: AppointmentStatus
    notes: str | None
    timezone: str
    manage_url: str | None = None


class AppointmentCreated(AppointmentPublic):
    """Returned only on create / manage-by-token (client already holds the token)."""

    cancel_token: str
    email_sent: bool = True


# --- Admin ---


class AdminLoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AdminAppointmentOut(BaseModel):
    """Admin agenda row — never includes cancel_token."""

    id: UUID
    service_id: UUID
    service_name: str
    staff_id: UUID
    staff_name: str
    client_name: str
    client_email: EmailStr
    client_phone: str
    start_at: datetime
    end_at: datetime
    status: AppointmentStatus
    notes: str | None
    timezone: str


class AppointmentStatusPatch(BaseModel):
    status: AppointmentStatus


class BlockCreate(BaseModel):
    staff_id: UUID | None = None
    start_at: datetime
    end_at: datetime
    reason: str | None = Field(default=None, max_length=200)

    @field_validator("start_at", "end_at")
    @classmethod
    def must_be_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Las fechas deben incluir zona horaria (offset o Z), no una fecha ingenua."
            )
        return value


class BlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    staff_id: UUID | None
    start_at: datetime
    end_at: datetime
    reason: str | None


class ServiceAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    duration_minutes: int
    buffer_minutes: int
    price_cents: int
    is_active: bool


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int = Field(ge=5, le=480)
    buffer_minutes: int = Field(default=0, ge=0, le=240)
    price_cents: int = Field(default=0, ge=0)
    is_active: bool = True


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    buffer_minutes: int | None = Field(default=None, ge=0, le=240)
    price_cents: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class StaffAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    role_title: str
    avatar_url: str | None
    email: str | None
    is_active: bool
    service_ids: list[UUID] = Field(default_factory=list)


class StaffCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    role_title: str = Field(min_length=1, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    email: EmailStr | None = None
    is_active: bool = True
    service_ids: list[UUID] = Field(default_factory=list)

    @field_validator("avatar_url")
    @classmethod
    def avatar_url_must_be_safe(cls, value: str | None) -> str | None:
        return _safe_url(value)


class StaffUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    role_title: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    email: EmailStr | None = None
    is_active: bool | None = None
    service_ids: list[UUID] | None = None

    @field_validator("avatar_url")
    @classmethod
    def avatar_url_must_be_safe(cls, value: str | None) -> str | None:
        return _safe_url(value)


class WeeklyScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    staff_id: UUID
    day_of_week: int
    start_time: time
    end_time: time


class WeeklyScheduleCreate(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time


class WeeklyScheduleUpdate(BaseModel):
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: time | None = None
    end_time: time | None = None


class SettingsUpdate(BaseModel):
    business_name: str | None = Field(default=None, min_length=2, max_length=200)
    niche_label_staff: str | None = Field(default=None, min_length=1, max_length=80)
    niche_label_service: str | None = Field(default=None, min_length=1, max_length=80)
    primary_color: str | None = Field(default=None, min_length=7, max_length=7)
    logo_url: str | None = Field(default=None, max_length=500)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    min_advance_hours: int | None = Field(default=None, ge=0, le=168)
    max_advance_days: int | None = Field(default=None, ge=1, le=365)
    cancellation_limit_hours: int | None = Field(default=None, ge=0, le=168)
    contact_phone: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=300)

    @field_validator("primary_color")
    @classmethod
    def primary_color_must_be_hex(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not _HEX_COLOR.fullmatch(value):
            raise ValueError("primary_color debe ser un color hexadecimal #RRGGBB.")
        return value.upper()

    @field_validator("logo_url")
    @classmethod
    def logo_url_must_be_safe(cls, value: str | None) -> str | None:
        return _safe_url(value)

    @field_validator("timezone")
    @classmethod
    def timezone_must_be_iana(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(
                "timezone debe ser una zona IANA válida (p. ej. Europe/Madrid)."
            ) from exc
        return value

