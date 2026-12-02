"""GET /api/availability."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.availability import compute_availability
from app.db import get_session
from app.schemas import AvailabilityResponse, AvailabilitySlot

router = APIRouter(tags=["availability"])


@router.get("/availability", response_model=AvailabilityResponse)
async def get_availability(
    service_id: UUID = Query(...),
    date: date = Query(..., description="YYYY-MM-DD en la zona del negocio"),
    staff_id: UUID | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> AvailabilityResponse:
    try:
        biz, _service, slots = await compute_availability(
            session,
            service_id=service_id,
            staff_id=staff_id,
            day=date,
        )
    except LookupError as exc:
        if str(exc) == "servicio_no_encontrado":
            raise HTTPException(status_code=404, detail="Servicio no encontrado.") from exc
        raise HTTPException(status_code=503, detail="Negocio no configurado.") from exc

    return AvailabilityResponse(
        date=date,
        timezone=biz.timezone,
        slots=[
            AvailabilitySlot(start_at=start, end_at=end, staff_id=sid)
            for start, end, sid in slots
        ],
    )
