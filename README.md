# Reservas white-label (portfolio + demo de producción)

Plantilla de **citas para un solo negocio**: configurable por nicho, desplegable en horas, con integridad de agenda en PostgreSQL.

Este repo está pensado para dos lecturas:

| Audiencia | Qué debe ver |
| --- | --- |
| **Negocio / prospecto** | Una demo en producción: reservar desde el móvil en ~3 pasos, correo con cancelación, panel del día |
| **CTO / revisión técnica** | Código senior: contrato explícito, exclusión de solapes en BD, tipado estricto, tests de reglas, despliegue reproducible |

No es un Calendly multitenant. Una instancia = un negocio. El valor es clonarla, cambiar `business_settings` / seed, y entregarla con marca propia.

## Documentación

- [`SPEC.md`](SPEC.md) — alcance comercial, modelo, API, pantallas, plan de entrega
- [`AGENTS.md`](AGENTS.md) — reglas de implementación y barra de calidad para agentes y contribuidores

## Demo en producción

> URL pública: *pendiente de despliegue* (Docker Compose + Caddy).  
> Cuando esté arriba: enlace aquí + credenciales/modo demo documentados.

Flujo que la demo debe cerrar siempre:

1. Elegir servicio → hueco → datos mínimos → confirmación  
2. Abrir el correo (o el enlace de gestión) y cancelar / ver detalle  
3. Entrar en `/admin` (acceso demo) y ver la agenda del día  

## Qué mirar primero (code review en 20 minutos)

1. **Anti-solape en el motor, no en la UI** — restricción `EXCLUDE USING gist` sobre citas `confirmed` (`SPEC.md` §4).  
2. **Disponibilidad alineada con esa regla** — mismo buffer, bloques y antelación.  
3. **White-label por config** — `GET /api/config` alimenta marca y reglas; el frontend no hardcodea el nicho.  
4. **Gestión sin cuenta** — `cancel_token` opaco para el cliente final.  
5. **Modo demo acotado** — `DEMO_MODE` solo en la instancia de escaparate.  
6. **Calidad de ingeniería** — `mypy --strict`, tests de solapes/timezone, Compose para local y prod.

## Stack

Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2.0 async · Alembic · PostgreSQL 16 · React · TypeScript · Vite · Tailwind · Mailpit/Resend · Docker Compose · Caddy

## Arranque local (previsto)

```bash
docker compose up -d postgres mailpit

cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000

cd ../frontend
npm install
npm run dev
```

- App: http://localhost:5173  
- API / Swagger: http://localhost:8000/docs  
- Mailpit: http://localhost:8025  

## Estado

- **Día 1 (backend):** FastAPI + modelos + Alembic con `EXCLUDE` gist (`occupy_end_at`) + disponibilidad + seed clínica + tests de reglas. Swagger en `:8000/docs`.
- **Día 2 (local):** API admin (JWT + demo-login) + SMTP a Mailpit + frontend React (`/`, `/cita/:token`, `/admin`). Flujo feliz verificado en viewport móvil.
- **Día 3:** Compose/Caddy, reset demo y demo HTTPS pública.
- Variables locales extra: `ADMIN_PASSWORD`, `JWT_SECRET` (ver `backend/.env.example`).
