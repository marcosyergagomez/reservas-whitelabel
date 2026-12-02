# Reservas white-label (portfolio + demo de producción)

Plantilla de **citas para un solo negocio**: configurable por nicho, desplegable en horas, con integridad de agenda en PostgreSQL.

| Audiencia | Qué debe ver |
| --- | --- |
| **Negocio / prospecto** | Demo en producción: reservar en el móvil en ~3 pasos, correo con cancelación, panel del día |
| **CTO / revisión técnica** | Contrato explícito, exclusión de solapes en BD, tipado estricto, tests de reglas, Compose reproducible |

No es un Calendly multitenant. Una instancia = un negocio. El valor es clonarla, cambiar `business_settings` / seed, y entregarla con marca propia.

## Documentación

- [`SPEC.md`](SPEC.md) — alcance comercial, modelo, API, pantallas, plan de entrega
- [`AGENTS.md`](AGENTS.md) — reglas de implementación y barra de calidad
- [`deploy/.env.example`](deploy/.env.example) — variables de la demo / producción (sin secretos reales)

## Demo en producción

**URL:** [https://marcosyergagomez.com/whitelabel](https://marcosyergagomez.com/whitelabel)

**Credenciales / modo demo (escaparate):**

- `DEMO_MODE=true` → botón **Acceso Demo** en `/admin` (sin contraseña de dueño)
- Login admin clásico: usuario implícito + `ADMIN_PASSWORD` (solo en el servidor; nunca en el repo)
- Correo de la demo: Mailpit **solo en loopback** del VPS (`127.0.0.1:8025`). No se publica en la URL pública (los correos llevan PII).

### Cómo probar el flujo feliz

1. Abre [la demo](https://marcosyergagomez.com/whitelabel) en el móvil → elige tratamiento → hueco → datos mínimos → confirma  
2. Desde `/cita/:token` (confirmación o correo): cancela o cambia la hora  
3. Entra en `/admin` → **Acceso Demo** → comprueba la agenda del día  

Para **inspeccionar el correo** en el escaparate (operador, no el público):

```bash
ssh -L 8025:127.0.0.1:8025 user@tu-vps
# luego http://127.0.0.1:8025 en tu máquina
```

### Vídeo (~60 s)

> Placeholder Loom: pega aquí la URL del vídeo del flujo feliz cuando esté grabado.

## Publicar la demo (Compose + Caddy)

Requisitos del operador:

1. Un VPS con Docker + Docker Compose  
2. Dominio (o subdominio) con registro **A/AAAA** apuntando a la IP del VPS  
3. Puertos **80** y **443** abiertos  

Pasos:

```bash
git clone https://github.com/marcosyergagomez/reservas-whitelabel.git
cd reservas-whitelabel
cp deploy/.env.example deploy/.env
# Edita DOMAIN, PUBLIC_BASE_URL, ACME_EMAIL, ADMIN_PASSWORD, JWT_SECRET, POSTGRES_PASSWORD
# Para escaparate: DEMO_MODE=true SEED_ON_START=true SMTP_HOST=mailpit SMTP_STARTTLS=false

# Cliente (sin Mailpit / reset):
docker compose -f deploy/docker-compose.yml --env-file deploy/.env up -d --build

# Escaparate demo (perfil demo = Mailpit + reset periódico):
docker compose -f deploy/docker-compose.yml --env-file deploy/.env --profile demo up -d --build
```

Con `--profile demo` levanta además Mailpit (SMTP interno + UI en loopback) y el worker que **resetea los datos demo** cada `DEMO_RESET_HOURS` (por defecto 6 h).

**Validación en CI:** el workflow ejecuta `docker compose … config` y `build` de las imágenes. Un `compose up` extremo a extremo en VPS real sigue siendo responsabilidad del operador (DNS + puertos).

**Bloqueo externo habitual:** sin DNS apuntando al host, Let's Encrypt no emite certificado. El artefacto `deploy/` está listo; falta solo la red del operador.

### Escaparate vs cliente

`deploy/.env.example` arranca **fail-closed** (`DEMO_MODE=false`, `SEED_ON_START=false`).

Para la **demo pública** del portfolio:

- `DEMO_MODE=true`, `SEED_ON_START=true`
- `docker compose … --profile demo up`
- `SMTP_HOST=mailpit`, `SMTP_PORT=1025`, `SMTP_STARTTLS=false`

Para un **cliente real**:

- Deja `DEMO_MODE=false`, `SEED_ON_START=false`
- `docker compose … up` **sin** `--profile demo` (no arranca Mailpit/reset)
- Apunta `SMTP_HOST` / `SMTP_PORT` / `SMTP_FROM` al proveedor
- Si el proveedor lo exige: `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_STARTTLS=true`

## Qué mirar primero (code review en ~20 minutos)

1. **Modelo + EXCLUDE gist** — `backend/app/models.py` y migración `001_initial_schema` (`occupy_end_at`, status `confirmed`)  
2. **Disponibilidad alineada** — `backend/app/availability.py` (buffer, bloques, antelación)  
3. **Tests de reglas** — `backend/tests/test_overlap.py`, timezone, antelación, cancelación, demo-login, SMTP auth  
4. **White-label** — `GET /api/config` → frontend sin nicho hardcodeado  
5. **Deploy** — `deploy/docker-compose.yml` + `deploy/Caddyfile` + reset demo (Mailpit no expuesto en HTTPS)

## Stack

Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2.0 async · Alembic · PostgreSQL 16 · React · TypeScript · Vite · Tailwind · Mailpit · Docker Compose · Caddy

## Arranque local (desarrollo)

```bash
docker run -d --name reservas-pg -e POSTGRES_USER=reservas -e POSTGRES_PASSWORD=reservas -e POSTGRES_DB=reservas -p 5432:5432 postgres:16-alpine
docker run -d --name reservas-mail -p 1025:1025 -p 8025:8025 axllent/mailpit:v1.27.4

cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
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

Stack completo como en producción (en una máquina con dominio o TLS interno a tu cargo):

```bash
cp deploy/.env.example deploy/.env
docker compose -f deploy/docker-compose.yml --env-file deploy/.env up -d --build
```

## Estado

MVP listo para portfolio: integridad de agenda en PostgreSQL, flujo público + gestión por token, panel admin, deploy Compose/Caddy y demo en [marcosyergagomez.com/whitelabel](https://marcosyergagomez.com/whitelabel).

## Follow-ups

- Pegar Loom del flujo feliz cuando esté grabado  
- Smoke `compose up` extremo a extremo en cada VPS nuevo (CI ya valida `config` + `build`)  

