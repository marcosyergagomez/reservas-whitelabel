# Blueprint Técnico y Comercial: Plantilla de Reservas y Citas (MVP)

Guía de construcción del MVP. No te desvíes del alcance comercial ni de la barra de ingeniería.

## 0. Doble objetivo (producción + portfolio senior)

Este producto se construye para que se pueda **enseñar**, no solo para que “compile”:

| Cara | Criterio de éxito |
| --- | --- |
| **Demo en producción** | URL pública HTTPS; un desconocido reserva en el móvil, recibe correo, cancela y el dueño ve la cita en `/admin` sin explicación |
| **Repo para CTOs** | En ~20 minutos de lectura se entiende el modelo, la integridad de agenda, el contrato API y que hay tests/despliegue serios |

Implicaciones de diseño:

- Prioriza reglas de negocio defendibles (exclusión gist, tokens opacos, timezone UTC) frente a features decorativas.
- La instancia demo usa datos realistas de un nicho y se resetea; no es un entorno sucio de desarrollo expuesto.
- El README es la portada del portfolio: enlaza la demo, el contrato y el orden de lectura del código.
- Todo lo que entre en `main` debe poder mostrarse en producción o justificarse como cimiento inmediato de esa demo.

Detalle operativo de calidad: `AGENTS.md`.

## 1. Objetivo y Regla de Alcance

El objetivo no es un SaaS multitenant tipo Calendly, sino una **instancia única white-label** que despliegas como demo hoy y clonas/adaptas en menos de 2 horas para cada negocio local (clínicas, estética, entrenadores, academias, despachos).

### Entra en la v1

- Reserva móvil en 3 pasos sin registro de usuario
- Gestión de horarios por profesional y servicio
- Prevención estricta de solapamientos (en PostgreSQL)
- Confirmación por correo con enlace de cancelación/reprogramación en 1 clic
- Panel de administración diario
- Modo demo precargado
- Despliegue reproducible (Compose + Caddy) con URL pública

### Queda fuera de la v1

- Pasarela de pagos con Stripe (extra presupuestado si el cliente lo pide)
- Recordatorios por WhatsApp Business API (fase 2)
- Multi-empresa en la misma base de datos
- Aplicaciones móviles nativas
- Analítica avanzada, i18n completa o un design system genérico

## 2. Stack Técnico

- **Backend:** Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 (async) + Alembic
- **Base de datos:** PostgreSQL 16 (restricciones de exclusión nativa para evitar citas duplicadas)
- **Frontend:** React + TypeScript + Vite + Tailwind CSS (mobile-first)
- **Notificaciones:** Correo transaccional vía SMTP (compatible con Resend SMTP u otro proveedor; en local, Mailpit)
- **Despliegue:** Docker Compose + Caddy (HTTPS automático en subdominio tipo `citas.tudominio.com`)

## 3. Arquitectura de Personalización Rápida ("White-Label")

Toda la identidad y reglas del negocio viven en `business_settings`. El frontend las consulta al arrancar (`GET /api/config`):

```json
{
  "business_name": "Clínica Fisioterapia Centro",
  "niche_label_staff": "Especialista",
  "niche_label_service": "Tratamiento",
  "primary_color": "#0F766E",
  "logo_url": "/assets/logo.svg",
  "timezone": "Europe/Madrid",
  "min_advance_hours": 2,
  "max_advance_days": 30,
  "cancellation_limit_hours": 12,
  "contact_phone": "+34 600 000 000",
  "address": "Calle Mayor 14, Madrid",
  "demo_mode": true
}
```

Cambiando estos valores (panel admin o `seed.py` por nicho), la misma app pasa de clínica a barbería o despacho.

## 4. Modelo de Datos (PostgreSQL)

Todas las fechas y horas se almacenan en `TIMESTAMPTZ` (UTC) y se proyectan a `business_settings.timezone`.

| Tabla | Campos clave | Propósito |
| --- | --- | --- |
| `business_settings` | id (singleton), business_name, primary_color, logo_url, timezone, min_advance_hours, max_advance_days, cancellation_limit_hours, niche_labels (JSONB) | Configuración visual y reglas globales |
| `services` | id (UUID), name, description, duration_minutes, buffer_minutes, price_cents, is_active | Catálogo de servicios |
| `staff` | id (UUID), name, role_title, avatar_url, email, is_active | Profesionales o recursos reservables |
| `staff_services` | staff_id, service_id | Relación N:M servicio ↔ profesional |
| `weekly_schedules` | id, staff_id, day_of_week (0-6), start_time, end_time | Horario laboral recurrente (turnos partidos permitidos) |
| `schedule_blocks` | id, staff_id (nullable), start_at, end_at, reason | Vacaciones, festivos o bloqueos; `staff_id` null cierra todo el negocio |
| `appointments` | id, service_id, staff_id, client_*, start_at, end_at, occupy_end_at, status, cancel_token, notes | Reservas con token de gestión sin contraseña; `occupy_end_at = end_at + buffer` |

### Regla crítica de integridad

`end_at` es el fin del servicio (lo que ve el cliente). `occupy_end_at` incluye el `buffer_minutes` del servicio y es lo que protege la agenda.

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE appointments
ADD CONSTRAINT no_overlapping_confirmed_appointments
EXCLUDE USING gist (
  staff_id WITH =,
  tstzrange(start_at, occupy_end_at) WITH &&
)
WHERE (status = 'confirmed');
```

Si dos peticiones llegan al mismo milisegundo para el mismo hueco (o invaden el buffer), PostgreSQL rechaza la segunda y la API responde **409 Conflict**.

## 5. Motor de Cálculo de Disponibilidad

Entrada: `service_id`, `staff_id` (o “cualquiera”) y `date` (`YYYY-MM-DD`).

1. `total_slot_minutes = duration_minutes + buffer_minutes`
2. Consultar `weekly_schedules` del profesional para ese `day_of_week` y convertir a `TIMESTAMPTZ` con la zona del negocio
3. Restar cruces con `schedule_blocks` y con `appointments` confirmadas
4. Filtrar huecos anteriores a `now() + min_advance_hours`
5. Trocear intervalos libres en inicios cada 15 o 30 minutos donde quepa `total_slot_minutes`

## 6. Contrato de Endpoints (API REST)

### Públicos (sin autenticación)

- `GET /api/config`
- `GET /api/services`
- `GET /api/staff?service_id=...`
- `GET /api/availability?service_id=...&staff_id=...&date=YYYY-MM-DD`
- `POST /api/appointments`
- `GET /api/appointments/manage/{cancel_token}`
- `POST /api/appointments/manage/{cancel_token}/cancel`
- `POST /api/appointments/manage/{cancel_token}/reschedule`

Notas de contrato:

- Cada hueco de `GET /api/availability` trae `staff_id`. Si el cliente eligió un hueco concreto, `POST /api/appointments` debe reenviar ese `staff_id`. Solo omitirlo cuando la UI diga explícitamente «Sin preferencia» (el backend asigna el primer profesional libre, ordenado por nombre).
- `start_at` debe ser timezone-aware (offset o `Z`); se normaliza al minuto. Naive → **422**.
- `occupy_end_at` se fija al crear con el `buffer_minutes` del servicio. Si más adelante se cambia el buffer en admin, hay que recalcular `occupy_end_at` de las citas `confirmed` afectadas (no queda implícito).
- `POST .../reschedule` body: `start_at` (+ `staff_id` si el hueco lo exige, igual que create). Solo citas `confirmed`; antelación = `cancellation_limit_hours` respecto al `start_at` actual; recalcula `end_at` / `occupy_end_at`; mismo `id` y `cancel_token`.

### Administración (sesión/JWT)

- `POST /api/admin/login`
- `POST /api/admin/demo-login` (solo si `DEMO_MODE=true`)
- `GET /api/admin/appointments?from=...&to=...&staff_id=...`
- `PATCH /api/admin/appointments/{id}/status`
- `POST /api/admin/blocks`
- CRUD `/api/admin/services`, `/api/admin/staff`, `/api/admin/settings`
- Horarios: `GET|POST /api/admin/staff/{id}/schedules`, `PATCH|DELETE /api/admin/schedules/{id}`

## 7. Pantallas Mínimas

### Flujo público `/` (máximo 3 pasos en móvil)

1. Servicio + profesional opcional (“Sin preferencia” por defecto)
2. Días disponibles + cuadrícula de horas (mañana / tarde)
3. Nombre, teléfono, email, notas opcionales → resumen + enlace `.ics`

### Gestión cliente `/cita/:token`

Detalle de la cita y cancelación / nueva hora sin llamar.

### Panel `/admin`

Agenda del día, filtro por profesional, bloqueo rápido, pestañas de servicios/equipo/horarios/marca. Banner demo si `DEMO_MODE=true`.

## 8. Plan de Ejecución (fases)

| Fase | Entregables | Criterio de cierre |
| --- | --- | --- |
| Núcleo de agenda | FastAPI, modelos, Alembic con EXCLUDE, motor de disponibilidad, tests de reglas, `seed.py` clínica | `pytest` + `mypy --strict` verdes; Swagger operativo; un CTO puede leer el modelo y la exclusión gist |
| Producto usable | Flujo 3 pasos mobile-first, `.ics`, `/cita/:token` (cancelar/reprogramar), `/admin`, Acceso Demo | Flujo feliz local: reservar → Mailpit → admin; UI presentable en móvil |
| Escaparate | Compose + Caddy, reset demo, README con URL pública, vídeo Loom ~60s | **HTTPS público** usable en venta fría + repo listo para compartir con un CTO |

## 9. Argumentario Comercial

- **Implantación:** 450 € – 750 € (pago único: marca, servicios, horarios, dominio)
- **Mantenimiento opcional:** 30 € – 50 €/mes (hosting, copias, soporte)
- **Gancho al negocio:** “Demo en producción con vuestro tipo de servicios; un cliente reserva en ~20 s desde el móvil.”
- **Gancho técnico (si el interlocutor es técnico):** “La agenda no se rompe a golpes de carrera: el solape lo rechaza PostgreSQL; el código y los tests están en el repo.”
