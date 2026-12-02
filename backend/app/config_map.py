"""Map BusinessSettings ORM row → public ConfigResponse."""

from __future__ import annotations

from app.models import BusinessSettings
from app.schemas import ConfigResponse


def config_from_business(biz: BusinessSettings, *, demo_mode: bool) -> ConfigResponse:
    labels = biz.niche_labels or {}
    return ConfigResponse(
        business_name=biz.business_name,
        niche_label_staff=str(labels.get("staff", "Profesional")),
        niche_label_service=str(labels.get("service", "Servicio")),
        primary_color=biz.primary_color,
        logo_url=biz.logo_url,
        timezone=biz.timezone,
        min_advance_hours=biz.min_advance_hours,
        max_advance_days=biz.max_advance_days,
        cancellation_limit_hours=biz.cancellation_limit_hours,
        contact_phone=biz.contact_phone,
        address=biz.address,
        demo_mode=demo_mode,
    )
