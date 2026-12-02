import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type {
  AppointmentCreated,
  AvailabilitySlot,
  BusinessConfig,
  Service,
  Staff,
} from "../api/types";
import {
  addDays,
  formatDateLong,
  formatTime,
  priceLabel,
  todayInTimezone,
} from "../lib/datetime";
import { buildIcs, downloadIcs } from "../lib/ics";

type Step = 1 | 2 | 3;

interface Props {
  config: BusinessConfig;
}

export default function BookingPage({ config }: Props) {
  const [step, setStep] = useState<Step>(1);
  const [services, setServices] = useState<Service[]>([]);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [serviceId, setServiceId] = useState<string | null>(null);
  const [staffId, setStaffId] = useState<string | null>(null);
  const [dateKey, setDateKey] = useState(() => todayInTimezone(config.timezone));
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]);
  const [selectedSlot, setSelectedSlot] = useState<AvailabilitySlot | null>(null);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<AppointmentCreated | null>(null);

  const [clientName, setClientName] = useState("");
  const [clientPhone, setClientPhone] = useState("");
  const [clientEmail, setClientEmail] = useState("");
  const [notes, setNotes] = useState("");

  const selectedService = services.find((s) => s.id === serviceId) ?? null;
  const days = useMemo(() => {
    const start = todayInTimezone(config.timezone);
    return Array.from({ length: config.max_advance_days }, (_, i) => addDays(start, i));
  }, [config.max_advance_days, config.timezone]);

  useEffect(() => {
    void (async () => {
      try {
        const list = await api.listServices();
        setServices(list);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "No se pudieron cargar los servicios.");
      }
    })();
  }, []);

  useEffect(() => {
    if (!serviceId) {
      setStaff([]);
      return;
    }
    void (async () => {
      try {
        const list = await api.listStaff(serviceId);
        setStaff(list);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "No se pudo cargar el equipo.");
      }
    })();
  }, [serviceId]);

  useEffect(() => {
    if (step !== 2 || !serviceId) {
      return;
    }
    let cancelled = false;
    setLoadingSlots(true);
    setError(null);
    void (async () => {
      try {
        const data = await api.getAvailability({
          serviceId,
          date: dateKey,
          staffId,
        });
        if (!cancelled) {
          setSlots(data.slots);
          setSelectedSlot(null);
        }
      } catch (err) {
        if (!cancelled) {
          setSlots([]);
          setError(
            err instanceof ApiError ? err.message : "No se pudo cargar la disponibilidad.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoadingSlots(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [step, serviceId, staffId, dateKey]);

  // When "Sin preferencia", availability returns one slot per staff; show unique starts.
  const displaySlots = useMemo(() => {
    if (staffId !== null) {
      return slots;
    }
    const seen = new Set<string>();
    const unique: AvailabilitySlot[] = [];
    for (const slot of slots) {
      if (seen.has(slot.start_at)) {
        continue;
      }
      seen.add(slot.start_at);
      unique.push(slot);
    }
    return unique;
  }, [slots, staffId]);

  const morning = displaySlots.filter(
    (s) => Number(formatTime(s.start_at, config.timezone).slice(0, 2)) < 14,
  );
  const afternoon = displaySlots.filter(
    (s) => Number(formatTime(s.start_at, config.timezone).slice(0, 2)) >= 14,
  );

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!selectedService || !selectedSlot) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const result = await api.createAppointment({
        service_id: selectedService.id,
        // Concrete slot always carries staff_id (SPEC §6); never invent another.
        staff_id: selectedSlot.staff_id,
        start_at: selectedSlot.start_at,
        client_name: clientName.trim(),
        client_email: clientEmail.trim(),
        client_phone: clientPhone.trim(),
        notes: notes.trim() || null,
      });
      setCreated(result);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo crear la cita.");
    } finally {
      setSubmitting(false);
    }
  }

  function downloadCalendar() {
    if (!created) {
      return;
    }
    const ics = buildIcs({
      title: `${created.service_name} — ${config.business_name}`,
      description: `Con ${created.staff_name}.`,
      location: config.address ?? config.business_name,
      startIso: created.start_at,
      endIso: created.end_at,
      uid: `${created.id}@reservas.local`,
    });
    downloadIcs(`cita-${created.id}.ics`, ics);
  }

  if (created) {
    return (
      <section className="animate-rise space-y-5">
        <BrandHeader config={config} />
        {created.email_sent === false ? (
          <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            La cita está reservada, pero no pudimos enviar el correo. Guarda el enlace de gestión
            de esta pantalla.
          </p>
        ) : null}
        <div className="rounded-2xl bg-white/90 p-5 shadow-soft">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/50">
            Cita confirmada
          </p>
          <h2 className="mt-2 font-display text-2xl text-ink">{created.service_name}</h2>
          <p className="mt-2 text-sm text-ink/70">
            {formatDateLong(created.start_at, config.timezone)} ·{" "}
            {formatTime(created.start_at, config.timezone)}
          </p>
          <p className="mt-1 text-sm text-ink/70">
            {config.niche_label_staff}: {created.staff_name}
          </p>
          <div className="mt-5 flex flex-col gap-2">
            <button type="button" className="btn-primary" onClick={downloadCalendar}>
              Añadir al calendario (.ics)
            </button>
            {created.manage_url ? (
              <Link className="btn-ghost text-center" to={`/cita/${created.cancel_token}`}>
                Ver, cancelar o cambiar hora
              </Link>
            ) : null}
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="animate-rise space-y-5">
      <BrandHeader config={config} />
      <StepDots step={step} />

      {error ? (
        <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}

      {step === 1 ? (
        <div className="space-y-4">
          <h2 className="font-display text-xl">Elige {config.niche_label_service.toLowerCase()}</h2>
          <div className="space-y-2">
            {services.map((service) => (
              <button
                key={service.id}
                type="button"
                className={`chip w-full ${serviceId === service.id ? "chip-active" : ""}`}
                onClick={() => {
                  setServiceId(service.id);
                  setStaffId(null);
                }}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold">{service.name}</p>
                    <p className="mt-1 text-xs text-ink/60">
                      {service.duration_minutes} min
                      {service.description ? ` · ${service.description}` : ""}
                    </p>
                  </div>
                  <span className="text-sm font-semibold">{priceLabel(service.price_cents)}</span>
                </div>
              </button>
            ))}
          </div>

          <h3 className="pt-2 text-sm font-semibold">
            {config.niche_label_staff} (opcional)
          </h3>
          <div className="grid grid-cols-1 gap-2">
            <button
              type="button"
              className={`chip ${staffId === null ? "chip-active" : ""}`}
              onClick={() => setStaffId(null)}
            >
              Sin preferencia
            </button>
            {staff.map((member) => (
              <button
                key={member.id}
                type="button"
                className={`chip ${staffId === member.id ? "chip-active" : ""}`}
                onClick={() => setStaffId(member.id)}
              >
                <p className="font-semibold">{member.name}</p>
                <p className="text-xs text-ink/60">{member.role_title}</p>
              </button>
            ))}
          </div>

          <button
            type="button"
            className="btn-primary w-full"
            disabled={!serviceId}
            onClick={() => setStep(2)}
          >
            Continuar
          </button>
        </div>
      ) : null}

      {step === 2 ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl">Elige día y hora</h2>
            <button type="button" className="text-sm font-semibold text-ink/60" onClick={() => setStep(1)}>
              Atrás
            </button>
          </div>

          <div className="flex gap-2 overflow-x-auto pb-1">
            {days.map((day) => {
              const label = formatDateLong(`${day}T12:00:00Z`, config.timezone);
              const short = label.split(",")[0] ?? label;
              return (
                <button
                  key={day}
                  type="button"
                  className={`chip min-w-[4.8rem] shrink-0 text-center ${dateKey === day ? "chip-active" : ""}`}
                  onClick={() => setDateKey(day)}
                >
                  <span className="block text-xs capitalize">{short}</span>
                  <span className="block text-sm font-semibold">{day.slice(8)}</span>
                </button>
              );
            })}
          </div>

          {loadingSlots ? (
            <p className="text-sm text-ink/60">Buscando huecos…</p>
          ) : (
            <>
              <SlotGroup
                title="Mañana"
                slots={morning}
                selected={selectedSlot}
                timezone={config.timezone}
                onSelect={setSelectedSlot}
              />
              <SlotGroup
                title="Tarde"
                slots={afternoon}
                selected={selectedSlot}
                timezone={config.timezone}
                onSelect={setSelectedSlot}
              />
              {displaySlots.length === 0 ? (
                <p className="text-sm text-ink/60">No hay huecos este día. Prueba otra fecha.</p>
              ) : null}
            </>
          )}

          <button
            type="button"
            className="btn-primary w-full"
            disabled={!selectedSlot}
            onClick={() => setStep(3)}
          >
            Continuar
          </button>
        </div>
      ) : null}

      {step === 3 && selectedService && selectedSlot ? (
        <form className="space-y-4" onSubmit={(e) => void onSubmit(e)}>
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl">Tus datos</h2>
            <button type="button" className="text-sm font-semibold text-ink/60" onClick={() => setStep(2)}>
              Atrás
            </button>
          </div>

          <div className="rounded-2xl border border-line bg-white/80 p-4 text-sm">
            <p className="font-semibold">{selectedService.name}</p>
            <p className="mt-1 text-ink/70">
              {formatDateLong(selectedSlot.start_at, config.timezone)} ·{" "}
              {formatTime(selectedSlot.start_at, config.timezone)}
            </p>
          </div>

          <label className="block space-y-1 text-sm">
            <span>Nombre</span>
            <input
              className="field"
              required
              minLength={2}
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span>Teléfono</span>
            <input
              className="field"
              required
              minLength={6}
              value={clientPhone}
              onChange={(e) => setClientPhone(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span>Email</span>
            <input
              className="field"
              type="email"
              required
              value={clientEmail}
              onChange={(e) => setClientEmail(e.target.value)}
            />
          </label>
          <label className="block space-y-1 text-sm">
            <span>Notas (opcional)</span>
            <textarea
              className="field min-h-20"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </label>

          <button type="submit" className="btn-primary w-full" disabled={submitting}>
            {submitting ? "Confirmando…" : "Confirmar cita"}
          </button>
        </form>
      ) : null}

      <p className="pt-2 text-center text-xs text-ink/45">
        <Link to="/admin" className="underline-offset-2 hover:underline">
          Acceso administración
        </Link>
      </p>
    </section>
  );
}

function isSafeLogoUrl(value: string | null): value is string {
  if (!value) {
    return false;
  }
  const lowered = value.trim().toLowerCase();
  if (lowered.startsWith("javascript:") || lowered.startsWith("data:") || lowered.startsWith("vbscript:")) {
    return false;
  }
  return lowered.startsWith("/") || lowered.startsWith("https://") || lowered.startsWith("http://");
}

function BrandHeader({ config }: { config: BusinessConfig }) {
  return (
    <header className="space-y-2">
      {isSafeLogoUrl(config.logo_url) ? (
        <img
          src={config.logo_url}
          alt=""
          className="h-12 w-12 rounded-xl object-cover"
          width={48}
          height={48}
        />
      ) : null}
      <p
        className="text-xs font-semibold uppercase tracking-[0.16em]"
        style={{ color: "var(--brand)" }}
      >
        Reserva online
      </p>
      <h1 className="font-display text-3xl leading-tight text-ink">{config.business_name}</h1>
      {config.address ? <p className="text-sm text-ink/60">{config.address}</p> : null}
      {config.contact_phone ? <p className="text-sm text-ink/60">{config.contact_phone}</p> : null}
    </header>
  );
}

function StepDots({ step }: { step: Step }) {
  return (
    <div className="flex gap-2">
      {[1, 2, 3].map((n) => (
        <span
          key={n}
          className={`h-1.5 flex-1 rounded-full ${n <= step ? "bg-[var(--brand)]" : "bg-line"}`}
        />
      ))}
    </div>
  );
}

function SlotGroup({
  title,
  slots,
  selected,
  timezone,
  onSelect,
}: {
  title: string;
  slots: AvailabilitySlot[];
  selected: AvailabilitySlot | null;
  timezone: string;
  onSelect: (slot: AvailabilitySlot) => void;
}) {
  if (slots.length === 0) {
    return null;
  }
  return (
    <div className="space-y-2">
      <h3 className="text-sm font-semibold text-ink/70">{title}</h3>
      <div className="grid grid-cols-3 gap-2">
        {slots.map((slot) => {
          const active =
            selected?.start_at === slot.start_at && selected.staff_id === slot.staff_id;
          return (
            <button
              key={`${slot.staff_id}-${slot.start_at}`}
              type="button"
              className={`chip text-center text-sm font-semibold ${active ? "chip-active" : ""}`}
              onClick={() => onSelect(slot)}
            >
              {formatTime(slot.start_at, timezone)}
            </button>
          );
        })}
      </div>
    </div>
  );
}
