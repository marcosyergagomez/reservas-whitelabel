"""FastAPI entrypoint — public booking API."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.admin import AdminError
from app.api import (
    admin_routes,
    appointments_routes,
    availability_routes,
    catalog,
    config_routes,
)
from app.appointments import AppointmentError
from app.config import get_settings

_settings = get_settings()
_docs = "/docs" if _settings.demo_mode else None
_openapi = "/openapi.json" if _settings.demo_mode else None

app = FastAPI(
    title="Reservas white-label",
    description="API de citas para un solo negocio. Integridad de agenda en PostgreSQL.",
    version="0.2.0",
    docs_url=_docs,
    redoc_url=None,
    openapi_url=_openapi,
)

_origins = _settings.cors_origin_list()
if _origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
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


@app.exception_handler(AppointmentError)
async def appointment_error_handler(
    _request: Request,
    exc: AppointmentError,
) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(AdminError)
async def admin_error_handler(
    _request: Request,
    exc: AdminError,
) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
