# AGENTS.md

Instrucciones para modificar este repositorio. El arranque local está en `README.md`. El alcance y el contrato viven en `SPEC.md`.

## Propósito del repositorio

Este proyecto tiene **dos audiencias a la vez**. Cada cambio debe servir a ambas:

1. **Producción / venta** — una demo pública que un negocio local puede abrir en el móvil y entender en segundos (reservar, recibir correo, cancelar, ver agenda en `/admin`).
2. **Revisión técnica (CTOs / hiring)** — un repo que se lee como trabajo senior: límites claros, integridad en la base de datos, contratos estables, tests que protegen reglas de negocio, despliegue reproducible y cero teatro.

No es un playground de features. No es un SaaS multitenant. Es una **instancia white-label** bien hecha: configurable, desplegable y defendible en una code review.

Antes de cambiar comportamiento, lee:

- `SPEC.md` — alcance, modelo, endpoints, pantallas
- `README.md` — cómo se presenta el proyecto y cómo levantarlo

Si el código y `SPEC.md` dicen cosas distintas, actualiza los dos en el mismo cambio.

## Identidad Git (obligatorio)

**Siempre** los `commit` y los `push` de este repositorio se hacen como la cuenta **`marcosyergagomez`**. Sin excepciones.

- Author y committer: `marcosyergagomez` / `347338504+marcosyergagomez@users.noreply.github.com`
- Remote: `https://github.com/marcosyergagomez/reservas-whitelabel.git` (o el SSH equivalente de esa cuenta)
- Autenticación `gh` / credenciales: cuenta activa **`marcosyergagomez`**
- **Prohibido** añadir `Co-authored-by: Cursor`, `cursoragent` u otros coautores automáticos
- **Prohibido** commitear o pushear como `MarcosYerga`, `cursoragent` u otra identidad
- Si Cursor u otra herramienta inyecta coautoría, quítala del mensaje **antes** de crear el commit
- Si un commit ya quedó mal atribuido, reescribe el historial local y haz force-push solo en este repo y solo para corregir identidad — no dejes a Cursor en Contributors

Este repo es portfolio personal: la historia de git debe mostrar un solo contribuyente humano, `marcosyergagomez`.

## Barra de calidad (nivel senior)

Escribe código que un CTO pueda auditar en 20 minutos y concluir “esto está bajo control”:

- **Integridad donde importa:** el anti-solape vive en PostgreSQL (`EXCLUDE USING gist`), no solo en un `if` de Python. La API traduce el rechazo a **409**.
- **Contratos explícitos:** rutas, estados (`confirmed` | `cancelled` | `completed` | `no_show`) y forma de `GET /api/config` no se inventan en el frontend.
- **Tipado estricto:** `mypy --strict` en backend; TypeScript sin `any` en frontend.
- **Pruebas de reglas, no de implementación:** solapes (incl. buffer/`occupy_end_at`), turnos partidos, timezone, antelación mínima, cancelación fuera de plazo, demo-login solo con `DEMO_MODE`.
- **Secretos fuera del artefacto:** nada de tokens, contraseñas o `.env` en commits, logs o respuestas.
- **Diffs pequeños y con intención:** un PR cuenta *por qué*; no mezcla refactor cosmético con cambio de contrato.
- **Producción primero:** lo que no se pueda enseñar en la URL pública o explicar en el README no es “casi listo”.

Evita: abstracciones prematuras, capas vacías, comentarios que narran lo obvio, features “por si acaso”, y pantallas que no cierran el flujo de venta.

## Alcance de la v1

**Entra:** reserva móvil en 3 pasos sin registro, horarios por profesional/servicio, anti-solapamiento estricto, correo de confirmación con cancelación/reprogramación por token, panel admin diario, modo demo, despliegue Docker Compose + Caddy.

**No entra:** Stripe, WhatsApp Business API, multi-empresa en la misma BD, apps nativas, dashboards analíticos, i18n completa, design system genérico.

No amplíes el alcance. Si hace falta algo fuera de v1, pregunta primero.

## Stack

- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic
- DB: PostgreSQL 16
- Frontend: React, TypeScript, Vite, Tailwind (mobile-first)
- Correo: SMTP / Resend; en local, Mailpit
- Despliegue: Docker Compose + Caddy

## Dónde vive cada cosa

- `backend/` — FastAPI, modelos, migraciones, disponibilidad, seeds, tests
- `frontend/` — flujo público `/`, gestión `/cita/:token`, panel `/admin`
- `deploy/` — Compose, Caddy, reset nocturno de datos demo
- `docs/` — notas auxiliares (el contrato canónico es `SPEC.md`)
- `SPEC.md` — alcance y contrato API/datos
- `README.md` — cara pública del repo (demo, stack, cómo leer el código)

## Límites de cambio

Antes de modificar más de 3 archivos o alterar un contrato entre backend y frontend, presenta el plan de archivos y espera confirmación.

El navegador habla solo con FastAPI bajo `/api`.

Branding y reglas salen de `business_settings` vía `GET /api/config`. No hardcodees colores, etiquetas de nicho, timezone ni antelaciones en el frontend.

Marcas temporales en UTC (`TIMESTAMPTZ`); proyección con `business_settings.timezone`.

## Integridad de citas

- Extensión `btree_gist`
- `EXCLUDE USING gist` sobre `staff_id` + `tstzrange(start_at, occupy_end_at)` donde `status = 'confirmed'`
- `occupy_end_at = end_at + buffer_minutes` (el cliente ve `end_at`; la agenda protege el buffer)
- Conflicto → **409**, sin aplicar nada
- El motor de `GET /api/availability` debe coincidir con esa regla (buffers, bloques, antelación)
- `start_at` en escritura debe ser timezone-aware (offset o `Z`); naive → **422**
- `cancel_token` = `secrets.token_urlsafe(32)`; nunca en logs ni listados públicos

## Módulos backend (no mezclar)

Un caso nuevo entra en el módulo de esa tarea:

- `models` / migraciones — tablas y exclusión gist
- `availability` — huecos libres
- `appointments` — crear / cancelar / reprogramar / gestionar por token
- `admin` — login, demo-login, agenda, bloques, CRUD
- `mail` — confirmación y enlaces de gestión (ver / cancelar / cambiar hora)
- `seed` — datos demo por nicho (clínica de fisioterapia por defecto)

## Frontend (no mezclar)

- Flujo público de 3 pasos fuera del panel admin
- `/cita/:token` — cliente final (detalle, cancelar o cambiar hora)
- `/admin` — agenda y configuración; banner solo si `DEMO_MODE=true`
- Branding desde `/api/config`
- `.ics` en el cliente tras confirmar; sin APIs externas de calendario

UX de la demo: mobile-first, pocos pasos, cero fricción. La pantalla debe vender el producto sin explicación.

## Demo en producción

La instancia pública es parte del producto:

- Datos realistas de un nicho (no “Test User 1”)
- Reset periódico para que la agenda no quede basura
- `DEMO_MODE=true` solo en esa instancia; en despliegues de cliente, `false`
- Correo observable en demo (o flujo equivalente documentado)
- Si rompes el flujo feliz de reserva → cancelación → admin, el cambio no está listo

## Textos y entorno

Respuestas de API en español, frases fijas. `.env` fuera del repositorio.

## Comprobar un cambio

Desde `backend/`:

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

Deja verde el lado que tocaste. Un cambio de regla de negocio sin test no se da por hecho.

## Estilo

Python 3.12, ~100 caracteres por línea. TypeScript sin `any` ni `console` en `src/`. Componentes de función. Comentarios en inglés, solo cuando aportan contexto no obvio.

Conserva identificadores publicados: tablas, estados de cita, rutas API. Prefiere nombres aburridos y precisos a ingenio.
