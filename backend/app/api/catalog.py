"""Public catalog: services and staff."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Service, Staff, StaffService
from app.schemas import ServiceOut, StaffOut

router = APIRouter(tags=["catalog"])


@router.get("/services", response_model=list[ServiceOut])
async def list_services(session: AsyncSession = Depends(get_session)) -> list[ServiceOut]:
    result = await session.execute(
        select(Service).where(Service.is_active.is_(True)).order_by(Service.name)
    )
    return [ServiceOut.model_validate(row) for row in result.scalars().all()]


@router.get("/staff", response_model=list[StaffOut])
async def list_staff(
    service_id: UUID | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[StaffOut]:
    stmt = select(Staff).where(Staff.is_active.is_(True))
    if service_id is not None:
        stmt = stmt.join(StaffService, StaffService.staff_id == Staff.id).where(
            StaffService.service_id == service_id
        )
    stmt = stmt.order_by(Staff.name)
    result = await session.execute(stmt)
    return [StaffOut.model_validate(row) for row in result.scalars().unique().all()]
