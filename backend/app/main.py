"""FastAPI entrypoint — public booking API (Day 1)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    admin_routes,
    appointments_routes,
    availability_routes,
    catalog,
    config_routes,
)

app = FastAPI(
    title="Reservas white-label",
    description="API de citas para un solo negocio. Integridad de agenda en PostgreSQL.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(config_routes.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(availability_routes.router, prefix="/api")
app.include_router(appointments_routes.router, prefix="/api")
app.include_router(admin_routes.router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Prefer a fixed Spanish phrase; keep field detail when the validator already wrote one."""
    message = "Los datos enviados no son válidos."
    for err in exc.errors():
        raw = err.get("msg")
        if isinstance(raw, str) and raw:
            cleaned = raw.removeprefix("Value error, ").strip()
            if cleaned:
                message = cleaned
                break
    return JSONResponse(status_code=422, content={"detail": message})


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
