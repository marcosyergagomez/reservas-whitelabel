# Plantilla de Reservas y Citas (MVP)

Aplicación white-label de reservas para un solo negocio. Alcance y contrato en [`SPEC.md`](SPEC.md). Instrucciones para agentes en [`AGENTS.md`](AGENTS.md).

## Estado

Repositorio inicial. El esqueleto de backend/frontend se montará según el plan de 3 días de `SPEC.md`.

## Arranque local (previsto)

```bash
# PostgreSQL + Mailpit
docker compose up -d postgres mailpit

# Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

- App: http://localhost:5173
- API / Swagger: http://localhost:8000/docs
- Mailpit: http://localhost:8025

## Stack

Python 3.12 · FastAPI · PostgreSQL 16 · React · Vite · Tailwind · Docker Compose · Caddy
