import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type {
  AdminAppointment,
  AppointmentStatus,
  BusinessConfig,
  ServiceAdmin,
  StaffAdmin,
  WeeklySchedule,
} from "../api/types";
import BrandHeader, { SegmentBar } from "../components/BrandHeader";
import { applyBrandColor } from "../lib/brand";
import {
  addDays,
  dayBoundsIso,
  formatTime,
  todayInTimezone,
} from "../lib/datetime";
import BrandTab from "./admin/BrandTab";
import SchedulesTab from "./admin/SchedulesTab";
import ServicesTab from "./admin/ServicesTab";
import TeamTab from "./admin/TeamTab";

type Tab = "agenda" | "services" | "team" | "schedules" | "brand";

const TAB_ORDER: Tab[] = ["agenda", "services", "team", "schedules", "brand"];

const TOKEN_KEY = "reservas_admin_token";

function statusLabel(status: AppointmentStatus): string {
  switch (status) {
    case "confirmed":
      return "Confirmada";
    case "cancelled":
      return "Cancelada";
    case "completed":
      return "Completada";
    case "no_show":
      return "No presentado";
  }
}

function statusChipClass(status: AppointmentStatus): string {
  switch (status) {
    case "confirmed":
      return "status-chip status-chip-confirmed";
    case "cancelled":
      return "status-chip status-chip-cancelled";
    case "completed":
      return "status-chip status-chip-completed";
    case "no_show":
      return "status-chip status-chip-no-show";
  }
}

interface Props {
  config: BusinessConfig;
}

export default function AdminPage({ config }: Props) {
  const [token, setToken] = useState<string | null>(() =>
    sessionStorage.getItem(TOKEN_KEY),
  );
  const [password, setPassword] = useState("");
  const [tab, setTab] = useState<Tab>("agenda");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [day, setDay] = useState(() => todayInTimezone(config.timezone));
  const [staffFilter, setStaffFilter] = useState<string>("");
  const [appointments, setAppointments] = useState<AdminAppointment[]>([]);
  const [staff, setStaff] = useState<StaffAdmin[]>([]);
  const [services, setServices] = useState<ServiceAdmin[]>([]);
  const [schedules, setSchedules] = useState<WeeklySchedule[]>([]);
  const [scheduleStaffId, setScheduleStaffId] = useState<string>("");
  const [settings, setSettings] = useState<BusinessConfig>(config);

  const [blockReason, setBlockReason] = useState("");
  const [blockHours, setBlockHours] = useState("1");

  const persistToken = (value: string | null) => {
    setToken(value);
    if (value) {
      sessionStorage.setItem(TOKEN_KEY, value);
    } else {
      sessionStorage.removeItem(TOKEN_KEY);
    }
  };

  const loadAgenda = useCallback(async (auth: string) => {
    const bounds = dayBoundsIso(day, config.timezone);
    const rows = await api.adminAppointments(auth, {
      from: bounds.from,
      to: bounds.to,
      staffId: staffFilter || undefined,
    });
    setAppointments(rows);
  }, [config.timezone, day, staffFilter]);

  const refreshCatalog = useCallback(async (auth: string) => {
    const [staffRows, serviceRows] = await Promise.all([
      api.adminListStaff(auth),
      api.adminListServices(auth),
    ]);
    setStaff(staffRows);
    setServices(serviceRows);
    setScheduleStaffId((current) => current || staffRows[0]?.id || "");
  }, []);

  useEffect(() => {
    if (!token) {
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        await refreshCatalog(token);
      } catch (err) {
        if (!cancelled) {
          if (err instanceof ApiError && err.status === 401) {
            persistToken(null);
          }
          setError(err instanceof ApiError ? err.message : "Error al cargar el panel.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, refreshCatalog]);

  useEffect(() => {
    if (!token || tab !== "agenda") {
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        await loadAgenda(token);
      } catch (err) {
        if (!cancelled) {
          if (err instanceof ApiError && err.status === 401) {
            persistToken(null);
          }
          setError(err instanceof ApiError ? err.message : "Error al cargar la agenda.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, tab, loadAgenda]);

  useEffect(() => {
    if (!token || tab !== "brand") {
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        const current = await api.adminGetSettings(token);
        if (!cancelled) {
          setSettings(current);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Error al cargar la marca.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, tab]);

  useEffect(() => {
    if (!token || !scheduleStaffId || tab !== "schedules") {
      return;
    }
    void (async () => {
      try {
        const rows = await api.adminListSchedules(token, scheduleStaffId);
        setSchedules(rows);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "No se pudieron cargar los horarios.");
      }
    })();
  }, [token, scheduleStaffId, tab]);

  async function login(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.adminLogin(password);
      persistToken(res.access_token);
      setPassword("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo iniciar sesión.");
    } finally {
      setBusy(false);
    }
  }

  async function demoLogin() {
    setBusy(true);
    setError(null);
    try {
      const res = await api.adminDemoLogin();
      persistToken(res.access_token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Acceso demo no disponible.");
    } finally {
      setBusy(false);
    }
  }

  async function patchStatus(id: string, status: AppointmentStatus) {
    if (!token) {
      return;
    }
    setError(null);
    try {
      await api.adminPatchStatus(token, id, status);
      await loadAgenda(token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo actualizar el estado.");
    }
  }

  async function quickBlock(event: FormEvent) {
    event.preventDefault();
    if (!token) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const hours = Number(blockHours);
      const start = new Date();
      start.setMinutes(0, 0, 0);
      const end = new Date(start.getTime() + hours * 60 * 60 * 1000);
      await api.adminCreateBlock(token, {
        staff_id: staffFilter || null,
        start_at: start.toISOString(),
        end_at: end.toISOString(),
        reason: blockReason.trim() || "Bloqueo rápido",
      });
      setBlockReason("");
      await loadAgenda(token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo crear el bloqueo.");
    } finally {
      setBusy(false);
    }
  }

  const tabs = useMemo(
    () =>
      [
        ["agenda", "Agenda"],
        ["services", "Servicios"],
        ["team", "Equipo"],
        ["schedules", "Horarios"],
        ["brand", "Marca"],
      ] as const,
    [],
  );

  const tabIndex = TAB_ORDER.indexOf(tab);

  if (!token) {
    return (
      <section className="animate-rise space-y-5">
        <BrandHeader config={config} eyebrow="Administración" />
        <SegmentBar total={3} activeIndex={0} />
        {config.demo_mode ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            Modo demo activo. Puedes entrar sin contraseña.
          </div>
        ) : null}
        {error ? (
          <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        ) : null}
        <form className="space-y-3 rounded-2xl bg-white/90 p-5 shadow-soft" onSubmit={(e) => void login(e)}>
          <label className="block space-y-1 text-sm">
            <span>Contraseña</span>
            <input
              className="field"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          <button type="submit" className="btn-primary w-full" disabled={busy}>
            Entrar
          </button>
        </form>
        {config.demo_mode ? (
          <button type="button" className="btn-ghost w-full" disabled={busy} onClick={() => void demoLogin()}>
            Acceso Demo
          </button>
        ) : null}
        <Link to="/" className="block text-center text-sm font-semibold text-ink/50">
          Volver a la reserva
        </Link>
      </section>
    );
  }

  return (
    <section className="animate-rise space-y-5">
      <BrandHeader
        config={config}
        eyebrow="Administración"
        showContact={false}
        trailing={
          <button
            type="button"
            className="text-sm font-semibold text-ink/50"
            onClick={() => persistToken(null)}
          >
            Salir
          </button>
        }
      />
      <SegmentBar total={TAB_ORDER.length} activeIndex={tabIndex < 0 ? 0 : tabIndex} />

      {config.demo_mode ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Instancia demo — los datos pueden reiniciarse.
        </div>
      ) : null}

      <div className="flex gap-2 overflow-x-auto pb-1">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`chip min-w-fit shrink-0 px-3 py-2 text-sm font-semibold ${
              tab === id ? "chip-active" : ""
            }`}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {error ? (
        <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}

      {tab === "agenda" ? (
        <div className="space-y-4">
          <h2 className="font-display text-xl">Agenda del día</h2>
          <div className="flex gap-2">
            <button type="button" className="btn-ghost px-3 py-2" onClick={() => setDay(addDays(day, -1))}>
              ←
            </button>
            <input
              className="field"
              type="date"
              value={day}
              onChange={(e) => setDay(e.target.value)}
            />
            <button type="button" className="btn-ghost px-3 py-2" onClick={() => setDay(addDays(day, 1))}>
              →
            </button>
          </div>

          <label className="block space-y-1 text-sm">
            <span>Filtrar {config.niche_label_staff.toLowerCase()}</span>
            <select
              className="field"
              value={staffFilter}
              onChange={(e) => setStaffFilter(e.target.value)}
            >
              <option value="">Todos</option>
              {staff.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.name}
                </option>
              ))}
            </select>
          </label>

          <form className="space-y-2 rounded-2xl border border-line bg-white/80 p-4" onSubmit={(e) => void quickBlock(e)}>
            <p className="text-sm font-semibold">Bloqueo rápido</p>
            <input
              className="field"
              placeholder="Motivo"
              value={blockReason}
              onChange={(e) => setBlockReason(e.target.value)}
            />
            <select
              className="field"
              value={blockHours}
              onChange={(e) => setBlockHours(e.target.value)}
            >
              <option value="1">1 hora desde ahora</option>
              <option value="2">2 horas desde ahora</option>
              <option value="4">4 horas desde ahora</option>
            </select>
            <button type="submit" className="btn-ghost w-full" disabled={busy}>
              Bloquear
            </button>
          </form>

          <div className="space-y-2">
            {appointments.length === 0 ? (
              <p className="text-sm text-ink/60">No hay citas este día.</p>
            ) : (
              appointments.map((appt) => (
                <article key={appt.id} className="rounded-2xl bg-white/90 p-4 shadow-soft">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold">
                        {formatTime(appt.start_at, config.timezone)} · {appt.service_name}
                      </p>
                      <p className="mt-1 text-sm text-ink/70">
                        {appt.client_name} · {appt.staff_name}
                      </p>
                      <span className={`mt-2 ${statusChipClass(appt.status)}`}>
                        {statusLabel(appt.status)}
                      </span>
                    </div>
                  </div>
                  {appt.status === "confirmed" ? (
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        className="btn-ghost px-3 py-2 text-xs"
                        onClick={() => void patchStatus(appt.id, "completed")}
                      >
                        Completada
                      </button>
                      <button
                        type="button"
                        className="btn-ghost px-3 py-2 text-xs"
                        onClick={() => void patchStatus(appt.id, "no_show")}
                      >
                        No presentado
                      </button>
                      <button
                        type="button"
                        className="btn-ghost border-red-200 px-3 py-2 text-xs text-red-700"
                        onClick={() => void patchStatus(appt.id, "cancelled")}
                      >
                        Cancelar
                      </button>
                    </div>
                  ) : null}
                </article>
              ))
            )}
          </div>
        </div>
      ) : null}

      {tab === "services" && token ? (
        <ServicesTab
          token={token}
          services={services}
          nicheLabel={config.niche_label_service}
          onChange={async () => {
            await refreshCatalog(token);
          }}
          onError={setError}
        />
      ) : null}

      {tab === "team" && token ? (
        <TeamTab
          token={token}
          staff={staff}
          services={services}
          nicheLabel={config.niche_label_staff}
          onChange={async () => {
            await refreshCatalog(token);
          }}
          onError={setError}
        />
      ) : null}

      {tab === "schedules" && token ? (
        <SchedulesTab
          token={token}
          staff={staff}
          staffId={scheduleStaffId}
          schedules={schedules}
          nicheLabel={config.niche_label_staff}
          onStaffChange={setScheduleStaffId}
          onReload={async () => {
            const rows = await api.adminListSchedules(token, scheduleStaffId);
            setSchedules(rows);
          }}
          onError={setError}
        />
      ) : null}

      {tab === "brand" && token ? (
        <BrandTab
          token={token}
          settings={settings}
          onSaved={(next) => {
            setSettings(next);
            applyBrandColor(next.primary_color);
          }}
          onError={setError}
        />
      ) : null}
    </section>
  );
}
