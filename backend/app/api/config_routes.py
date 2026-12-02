"""GET /api/config — white-label branding and booking rules."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.availability import get_business_settings
from app.config import get_settings
from app.db import get_session
from app.schemas import ConfigResponse

router = APIRouter(tags=["config"])


@router.get("/config", response_model=ConfigResponse)
async def read_config(session: AsyncSession = Depends(get_session)) -> ConfigResponse:
    try:
        biz = await get_business_settings(session)
    except LookupError as exc:
        raise HTTPException(status_code=503, detail="Negocio no configurado.") from exc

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
        demo_mode=get_settings().demo_mode,
    )
