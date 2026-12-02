"""GET /api/config — white-label branding and booking rules."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.availability import get_business_settings
from app.config import get_settings
from app.config_map import config_from_business
from app.db import get_session
from app.schemas import ConfigResponse

router = APIRouter(tags=["config"])


@router.get("/config", response_model=ConfigResponse)
async def read_config(session: AsyncSession = Depends(get_session)) -> ConfigResponse:
    try:
        biz = await get_business_settings(session)
    except LookupError as exc:
        raise HTTPException(status_code=503, detail="Negocio no configurado.") from exc
    return config_from_business(biz, demo_mode=get_settings().demo_mode)
