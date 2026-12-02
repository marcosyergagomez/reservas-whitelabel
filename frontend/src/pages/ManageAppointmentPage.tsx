import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type {
  AppointmentCreated,
  AvailabilitySlot,
  BusinessConfig,
} from "../api/types";
import {
  addDays,
  formatDateLong,
  formatDateTime,
  formatTime,
  todayInTimezone,
} from "../lib/datetime";
import { buildIcs, downloadIcs } from "../lib/ics";

interface Props {
  config: BusinessConfig;
}

export default function ManageAppointmentPage({ config }: Props) {
  const { token = "" } = useParams();
  const [appt, setAppt] = useState<AppointmentCreated | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [picking, setPicking] = useState(false);
  const [dateKey, setDateKey] = useState(() => todayInTimezone(config.timezone));
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]);
  const [selectedSlot, setSelectedSlot] = useState<AvailabilitySlot | null>(null);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [justRescheduled, setJustRescheduled] = useState(false);
  const [emailFailed, setEmailFailed] = useState(false);

  const days = useMemo(() => {
    const start = todayInTimezone(config.timezone);
    return Array.from({ length: config.max_advance_days }, (_, i) => addDays(start, i));
  }, [config.max_advance_days, config.timezone]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const data = await api.getManagedAppointment(token);
        if (!cancelled) {
          setAppt(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "No encontramos esa cita.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    if (!picking || !appt || appt.status !== "confirmed") {
      return;
    }
    let cancelled = false;
    setLoadingSlots(true);
    setError(null);
    void (async () => {
      try {
        const data = await api.getAvailability({
          serviceId: appt.service_id,
          date: dateKey,
          staffId: appt.staff_id,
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
  }, [picking, appt, dateKey]);

  const morning = slots.filter(
    (s) => Number(formatTime(s.start_at, config.timezone).slice(0, 2)) < 14,
  );
  const afternoon = slots.filter(
    (s) => Number(formatTime(s.start_at, config.timezone).slice(0, 2)) >= 14,
  );

  async function cancel() {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.cancelManagedAppointment(token);
      setAppt((prev) =>
        prev
          ? {
              ...prev,
              status: updated.status,
              manage_url: null,
            }
          : prev,
      );
      setPicking(false);
      setJustRescheduled(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cancelar la cita.");
    } finally {
      setBusy(false);
    }
  }

  async function confirmReschedule() {
    if (!selectedSlot) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await api.rescheduleManagedAppointment(token, {
        start_at: selectedSlot.start_at,
        staff_id: selectedSlot.staff_id,
      });
      setAppt(updated);
      setPicking(false);
      setSelectedSlot(null);
      setJustRescheduled(true);
      setEmailFailed(updated.email_sent === false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cambiar la hora.");
    } finally {
      setBusy(false);
    }
  }

  function downloadCalendar() {
    if (!appt) {
      return;
    }
    const ics = buildIcs({
      title: `${appt.service_name} — ${config.business_name}`,
      description: `Con ${appt.staff_name}.`,
      location: config.address ?? config.business_name,
      startIso: appt.start_at,
      endIso: appt.end_at,
      uid: `${appt.id}@reservas.local`,
    });
    downloadIcs(`cita-${appt.id}.ics`, ics);
  }

  if (loading) {
    return <p className="pt-16 text-center text-sm text-ink/60">Cargando cita…</p>;
  }

  if (!appt) {
    return (
      <section className="space-y-4 pt-10 text-center">
        <p className="text-sm text-red-700">{error ?? "Cita no encontrada."}</p>
        <Link to="/" className="btn-ghost inline-flex">
          Volver a reservar
        </Link>
      </section>
    );
  }

  const cancelled = appt.status === "cancelled";

  return (
    <section className="animate-rise space-y-5 pt-2">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/50">
          Tu cita
        </p>
        <h1 className="mt-1 font-display text-3xl text-ink">{config.business_name}</h1>
      </header>

      <div className="rounded-2xl bg-white/90 p-5 shadow-soft">
        <p className="text-xs font-semibold uppercase tracking-[0.12em] text-ink/50">
          {appt.status === "confirmed"
            ? justRescheduled
              ? "Hora actualizada"
              : "Confirmada"
            : appt.status === "cancelled"
              ? "Cancelada"
              : appt.status}
        </p>
        <h2 className="mt-2 font-display text-2xl">{appt.service_name}</h2>
        <p className="mt-2 text-sm text-ink/70">
          {formatDateTime(appt.start_at, config.timezone)}
        </p>
        <p className="mt-1 text-sm text-ink/70">
          {config.niche_label_staff}: {appt.staff_name}
        </p>
        <p className="mt-3 text-sm text-ink/60">{appt.client_name}</p>
      </div>

      {error ? (
        <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}

      {emailFailed && !cancelled ? (
        <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          La hora se actualizó, pero no pudimos enviar el correo. Guarda el enlace de esta
          pantalla para gestionar la cita.
        </p>
      ) : null}

      {justRescheduled && !cancelled ? (
        <button type="button" className="btn-primary w-full" onClick={downloadCalendar}>
          Añadir al calendario (.ics)
        </button>
      ) : null}

      {!cancelled && picking ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl">Nueva fecha y hora</h2>
            <button
              type="button"
              className="text-sm font-semibold text-ink/60"
              disabled={busy}
              onClick={() => {
                setPicking(false);
                setSelectedSlot(null);
                setError(null);
              }}
            >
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
          ) : slots.length === 0 ? (
            <p className="text-sm text-ink/60">No hay huecos este día. Prueba otra fecha.</p>
          ) : (
            <div className="space-y-4">
              {morning.length > 0 ? (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-ink/50">
                    Mañana
                  </p>
                  <div className="grid grid-cols-3 gap-2">
                    {morning.map((slot) => (
                      <button
                        key={`${slot.start_at}-${slot.staff_id}`}
                        type="button"
                        className={`chip text-center ${selectedSlot?.start_at === slot.start_at ? "chip-active" : ""}`}
                        onClick={() => setSelectedSlot(slot)}
                      >
                        {formatTime(slot.start_at, config.timezone)}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}
              {afternoon.length > 0 ? (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-ink/50">
                    Tarde
                  </p>
                  <div className="grid grid-cols-3 gap-2">
                    {afternoon.map((slot) => (
                      <button
                        key={`${slot.start_at}-${slot.staff_id}`}
                        type="button"
                        className={`chip text-center ${selectedSlot?.start_at === slot.start_at ? "chip-active" : ""}`}
                        onClick={() => setSelectedSlot(slot)}
                      >
                        {formatTime(slot.start_at, config.timezone)}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>
          )}

          <button
            type="button"
            className="btn-primary w-full"
            disabled={busy || !selectedSlot}
            onClick={() => void confirmReschedule()}
          >
            {busy ? "Guardando…" : "Confirmar nueva hora"}
          </button>
        </div>
      ) : null}

      {!cancelled && !picking ? (
        <div className="flex flex-col gap-2">
          <button
            type="button"
            className="btn-primary w-full"
            disabled={busy}
            onClick={() => {
              setJustRescheduled(false);
              setPicking(true);
              setError(null);
            }}
          >
            Cambiar hora
          </button>
          <button
            type="button"
            className="btn-ghost w-full border-red-200 text-red-700"
            disabled={busy}
            onClick={() => void cancel()}
          >
            {busy ? "Cancelando…" : "Cancelar cita"}
          </button>
        </div>
      ) : null}

      {cancelled ? (
        <Link to="/" className="btn-primary w-full text-center">
          Reservar otra hora
        </Link>
      ) : null}

      <p className="text-center text-xs text-ink/45">
        Puedes cancelar o cambiar la hora hasta {config.cancellation_limit_hours} h antes.
      </p>
    </section>
  );
}
