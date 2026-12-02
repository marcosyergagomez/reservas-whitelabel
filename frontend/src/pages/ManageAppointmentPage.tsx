import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { AppointmentCreated, BusinessConfig } from "../api/types";
import { formatDateTime } from "../lib/datetime";

interface Props {
  config: BusinessConfig;
}

export default function ManageAppointmentPage({ config }: Props) {
  const { token = "" } = useParams();
  const [appt, setAppt] = useState<AppointmentCreated | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo cancelar la cita.");
    } finally {
      setBusy(false);
    }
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
            ? "Confirmada"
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

      {!cancelled ? (
        <button
          type="button"
          className="btn-ghost w-full border-red-200 text-red-700"
          disabled={busy}
          onClick={() => void cancel()}
        >
          {busy ? "Cancelando…" : "Cancelar cita"}
        </button>
      ) : (
        <Link to="/" className="btn-primary w-full text-center">
          Reservar otra hora
        </Link>
      )}

      <p className="text-center text-xs text-ink/45">
        Puedes cancelar hasta {config.cancellation_limit_hours} h antes.
      </p>
    </section>
  );
}
