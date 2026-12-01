# AGENTS.md

Instrucciones para modificar este repositorio. El arranque local está en `README.md`. El alcance y el contrato viven en `SPEC.md`.

## Proyecto

Plantilla white-label de **reservas y citas** para negocios locales (clínicas, estética, entrenadores, academias, despachos). Una instancia = un negocio. No es un SaaS multitenant.

Antes de cambiar comportamiento, lee:

- `SPEC.md` — alcance comercial, modelo de datos, endpoints y pantallas
- `README.md` — cómo levantar local

Si el código y `SPEC.md` dicen cosas distintas, actualiza los dos en el mismo cambio.

## Alcance de la v1

**Entra:** reserva móvil en 3 pasos sin registro, horarios por profesional/servicio, anti-solapamiento estricto, correo de confirmación con cancelación/reprogramación por token, panel admin diario, modo demo.

**No entra:** Stripe, WhatsApp Business API, multi-empresa en la misma BD, apps nativas.

No amplíes el alcance “por si acaso”. Si hace falta algo fuera de v1, pregunta primero.

## Stack

- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic
- DB: PostgreSQL 16
- Frontend: React, TypeScript, Vite, Tailwind (mobile-first)
- Correo: SMTP / Resend; en local, Mailpit
- Despliegue: Docker Compose + Caddy

## Dónde vive cada cosa

- `backend/` — FastAPI, modelos SQLAlchemy, migraciones Alembic, motor de disponibilidad, seeds
- `frontend/` — React + Vite; flujo público `/`, gestión `/cita/:token`, panel `/admin`
- `deploy/` — Docker Compose, Caddy, tareas de reset demo
- `docs/` — notas operativas y comerciales auxiliares (el contrato canónico es `SPEC.md`)
- `SPEC.md` — única fuente de alcance y contrato API/datos

## Límites

Antes de modificar más de 3 archivos o alterar un contrato entre backend y frontend, presenta el plan de archivos y espera confirmación.

El navegador habla solo con FastAPI bajo `/api`. No introduzcas un segundo servidor HTTP de aplicación.

La identidad y las reglas del negocio salen de `business_settings` vía `GET /api/config`. No hardcodees colores, etiquetas de nicho, timezone ni antelaciones en el frontend: léelos de la config.

Todas las marcas temporales se guardan en UTC (`TIMESTAMPTZ`) y se proyectan con `business_settings.timezone`.

## Integridad de citas

La prevención de solapes es responsabilidad de PostgreSQL, no solo de la aplicación:

- Extensión `btree_gist`
- Restricción `EXCLUDE USING gist` sobre `staff_id` + `tstzrange(start_at, end_at)` para filas `status = 'confirmed'`
- Conflicto de reserva → respuesta **409**, sin aplicar nada

El motor de disponibilidad (`GET /api/availability`) debe coincidir con esa regla: mismos buffers, bloques y antelación mínima.

Los tokens de gestión (`cancel_token`) son secretos opacos (`secrets.token_urlsafe(32)`). No los registres en logs ni los expongas en listados admin públicos.

## Módulos backend (no mezclar)

Parte el trabajo por responsabilidad. Un caso nuevo entra en el módulo de esa tarea; no lo pegues al final del archivo que tenías abierto.

- `models` / migraciones — tablas y la exclusión gist
- `availability` — cálculo de huecos libres
- `appointments` — crear, cancelar y gestionar por token
- `admin` — login, demo-login, agenda, bloques, CRUD de servicios/staff/settings
- `mail` — confirmación y enlaces de gestión
- `seed` — datos demo por nicho (clínica de fisioterapia por defecto)

## Frontend (no mezclar)

- Flujo público de 3 pasos en rutas/páginas propias; no lo metas dentro del panel admin
- `/cita/:token` — gestión del cliente final
- `/admin` — agenda, bloqueos y configuración
- Branding (color, logo, etiquetas) desde `/api/config` al arrancar
- Generación `.ics` en el cliente tras confirmar; sin APIs externas de calendario

## Textos y entorno

Respuestas de API en español, frases fijas y estables. Secretos, cookies y contraseñas fuera de logs, respuestas y commits. `.env` permanece fuera del repositorio.

`DEMO_MODE=true` habilita `POST /api/admin/demo-login` y el banner de demo. En producción real del cliente, `DEMO_MODE=false`.

## Comprobar un cambio

Desde `backend/` (con el entorno activo):

```bash
ruff check .
mypy --strict
pytest
```

Desde `frontend/`:

```bash
npm run lint
npm test
npm run build
```

Levanta PostgreSQL y Mailpit con Docker Compose según `README.md`. Ejecuta el comprobador del lado que modificaste y déjalo verde antes de dar el cambio por hecho.

## Estilo

Python 3.12, líneas de ~100 caracteres. TypeScript sin `any` y sin `console` en `src/`. Componentes de función. Comentarios del código en inglés.

Conserva los identificadores ya publicados: nombres de tablas, estados de cita (`confirmed`, `cancelled`, `completed`, `no_show`) y rutas de la API. Añade la prueba del comportamiento que toques.
