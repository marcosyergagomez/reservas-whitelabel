# Blueprint Técnico y Comercial: Plantilla de Reservas y Citas (MVP)

Este documento es la guía de construcción del MVP. Úsalo para no desviarte del alcance comercial.

## 1. Objetivo y Regla de Alcance

El objetivo no es construir un SaaS multitenant complejo tipo Calendly, sino una aplicación de **instancia única altamente configurable (white-label)** que puedas desplegar en tu servidor como demo hoy y clonar/adaptar en menos de 2 horas para cada negocio local que te contrate (clínicas, centros de estética, entrenadores, academias o despachos).

### Entra en la v1

- Reserva móvil en 3 pasos sin registro de usuario
- Gestión de horarios por profesional y servicio
- Prevención estricta de solapamientos
- Confirmación por correo con enlace de cancelación/reprogramación en 1 clic
- Panel de administración diario
- Modo demo precargado

### Queda fuera de la v1

- Pasarela de pagos con Stripe (extra presupuestado si el cliente lo pide)
- Recordatorios por WhatsApp Business API (fase 2)
- Multi-empresa en la misma base de datos
- Aplicaciones móviles nativas

## 2. Stack Técnico

- **Backend:** Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 (async) + Alembic
- **Base de datos:** PostgreSQL 16 (restricciones de exclusión nativa para evitar citas duplicadas)
- **Frontend:** React + TypeScript + Vite + Tailwind CSS (mobile-first)
- **Notificaciones:** Correo transaccional vía SMTP o API de Resend (en local, Mailpit)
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
  "address": "Calle Mayor 14, Madrid"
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
| `appointments` | id, service_id, staff_id, client_*, start_at, end_at, status, cancel_token, notes | Reservas con token de gestión sin contraseña |

### Regla crítica de integridad

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE appointments
ADD CONSTRAINT no_overlapping_confirmed_appointments
EXCLUDE USING gist (
  staff_id WITH =,
  tstzrange(start_at, end_at) WITH &&
)
WHERE (status = 'confirmed');
```

Si dos peticiones llegan al mismo milisegundo para el mismo hueco, PostgreSQL rechaza la segunda y la API responde **409 Conflict**.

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

### Administración (sesión/JWT)

- `POST /api/admin/login`
- `POST /api/admin/demo-login` (solo si `DEMO_MODE=true`)
- `GET /api/admin/appointments?from=...&to=...&staff_id=...`
- `PATCH /api/admin/appointments/{id}/status`
- `POST /api/admin/blocks`
- CRUD `/api/admin/services`, `/api/admin/staff`, `/api/admin/settings`

## 7. Pantallas Mínimas

### Flujo público `/` (máximo 3 pasos en móvil)

1. Servicio + profesional opcional (“Sin preferencia” por defecto)
2. Días disponibles + cuadrícula de horas (mañana / tarde)
3. Nombre, teléfono, email, notas opcionales → resumen + enlace `.ics`

### Gestión cliente `/cita/:token`

Detalle de la cita y cancelación / nueva hora sin llamar.

### Panel `/admin`

Agenda del día, filtro por profesional, bloqueo rápido, pestañas de servicios/horarios/marca. Banner demo si `DEMO_MODE=true`.

## 8. Plan de Ejecución (3 días)

| Día | Entregables | Criterio de cierre |
| --- | --- | --- |
| 1 | FastAPI, modelos, Alembic con EXCLUDE, motor de disponibilidad, tests, `seed.py` clínica | pytest verde + Swagger |
| 2 | Flujo 3 pasos, `.ics`, `/cita/:token`, `/admin`, Acceso Demo | Reservar desde móvil, correo en Mailpit, ver cita en admin |
| 3 | Docker Compose + Caddy, cron de reset demo, vídeo Loom 60s | HTTPS público + vídeo de venta |

## 9. Argumentario Comercial

- **Implantación:** 450 € – 750 € (pago único: marca, servicios, horarios, dominio)
- **Mantenimiento opcional:** 30 € – 50 €/mes (hosting, copias, soporte)
- **Gancho:** demo del sector lista; reserva en ~20 segundos desde el móvil sin coger el teléfono
