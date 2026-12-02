"""Public API contracts (Pydantic v2)."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import AppointmentStatus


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
