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
import { applyBrandColor } from "../lib/brand";
import {
  addDays,
  dayBoundsIso,
  formatTime,
  todayInTimezone,
} from "../lib/datetime";

type Tab = "agenda" | "services" | "team" | "schedules" | "brand";

const DAY_NAMES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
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

  if (!token) {
    return (
      <section className="animate-rise space-y-5 pt-4">
        <header>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/50">
            Administración
          </p>
          <h1 className="mt-1 font-display text-3xl">{config.business_name}</h1>
        </header>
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
        <Link to="/" className="block text-center text-sm text-ink/50">
          Volver a la reserva
        </Link>
      </section>
    );
  }

  return (
    <section className="animate-rise space-y-4 pt-2">
      <header className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/50">Panel</p>
          <h1 className="font-display text-2xl">{config.business_name}</h1>
        </div>
        <button
          type="button"
          className="text-xs font-semibold text-ink/50"
          onClick={() => persistToken(null)}
        >
          Salir
        </button>
      </header>

      {config.demo_mode ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Instancia demo — los datos pueden reiniciarse.
        </div>
      ) : null}

      <div className="flex gap-1 overflow-x-auto">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`rounded-full px-3 py-2 text-sm font-semibold ${
              tab === id ? "bg-[var(--brand)] text-white" : "bg-white/80 text-ink/70"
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
                    <div>
                      <p className="text-sm font-semibold">
                        {formatTime(appt.start_at, config.timezone)} · {appt.service_name}
                      </p>
                      <p className="mt-1 text-sm text-ink/70">
                        {appt.client_name} · {appt.staff_name}
                      </p>
                      <p className="mt-1 text-xs uppercase tracking-wide text-ink/45">
                        {statusLabel(appt.status)}
                      </p>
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

function TeamTab({
  token,
  staff,
  services,
  nicheLabel,
  onChange,
  onError,
}: {
  token: string;
  staff: StaffAdmin[];
  services: ServiceAdmin[];
  nicheLabel: string;
  onChange: () => Promise<void>;
  onError: (msg: string | null) => void;
}) {
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [email, setEmail] = useState("");
  const [serviceIds, setServiceIds] = useState<string[]>([]);

  function toggleService(id: string) {
    setServiceIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  async function createMember(event: FormEvent) {
    event.preventDefault();
    onError(null);
    try {
      await api.adminCreateStaff(token, {
        name: name.trim(),
        role_title: role.trim() || nicheLabel,
        email: email.trim() || null,
        is_active: true,
        service_ids: serviceIds,
      });
      setName("");
      setRole("");
      setEmail("");
      setServiceIds([]);
      await onChange();
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "No se pudo crear el profesional.");
    }
  }

  return (
    <div className="space-y-4">
      <form className="space-y-2 rounded-2xl border border-line bg-white/80 p-4" onSubmit={(e) => void createMember(e)}>
        <p className="text-sm font-semibold">Nuevo {nicheLabel.toLowerCase()}</p>
        <input className="field" placeholder="Nombre" required value={name} onChange={(e) => setName(e.target.value)} />
        <input className="field" placeholder="Rol" value={role} onChange={(e) => setRole(e.target.value)} />
        <input
          className="field"
          type="email"
          placeholder="Email (opcional)"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <div className="space-y-1">
          <p className="text-xs font-semibold text-ink/60">Servicios</p>
          {services.map((service) => (
            <label key={service.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={serviceIds.includes(service.id)}
                onChange={() => toggleService(service.id)}
              />
              <span>{service.name}</span>
            </label>
          ))}
        </div>
        <button type="submit" className="btn-primary w-full">
          Añadir
        </button>
      </form>

      <div className="space-y-2">
        {staff.map((member) => (
          <div key={member.id} className="rounded-2xl bg-white/90 p-4 shadow-soft">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold">{member.name}</p>
                <p className="text-xs text-ink/60">{member.role_title}</p>
              </div>
              <button
                type="button"
                className="text-xs font-semibold text-ink/50"
                onClick={() =>
                  void api
                    .adminPatchStaff(token, member.id, { is_active: !member.is_active })
                    .then(onChange)
                    .catch((err: unknown) =>
                      onError(err instanceof ApiError ? err.message : "No se pudo actualizar."),
                    )
                }
              >
                {member.is_active ? "Desactivar" : "Activar"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ServicesTab({
  token,
  services,
  nicheLabel,
  onChange,
  onError,
}: {
  token: string;
  services: ServiceAdmin[];
  nicheLabel: string;
  onChange: () => Promise<void>;
  onError: (msg: string | null) => void;
}) {
  const [name, setName] = useState("");
  const [duration, setDuration] = useState("50");
  const [buffer, setBuffer] = useState("10");
  const [price, setPrice] = useState("40");

  async function createService(event: FormEvent) {
    event.preventDefault();
    onError(null);
    try {
      await api.adminCreateService(token, {
        name: name.trim(),
        duration_minutes: Number(duration),
        buffer_minutes: Number(buffer),
        price_cents: Math.round(Number(price) * 100),
        is_active: true,
      });
      setName("");
      await onChange();
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "No se pudo crear el servicio.");
    }
  }

  return (
    <div className="space-y-4">
      <form className="space-y-2 rounded-2xl border border-line bg-white/80 p-4" onSubmit={(e) => void createService(e)}>
        <p className="text-sm font-semibold">Nuevo {nicheLabel.toLowerCase()}</p>
        <input className="field" placeholder="Nombre" required value={name} onChange={(e) => setName(e.target.value)} />
        <div className="grid grid-cols-3 gap-2">
          <input className="field" type="number" min={5} value={duration} onChange={(e) => setDuration(e.target.value)} />
          <input className="field" type="number" min={0} value={buffer} onChange={(e) => setBuffer(e.target.value)} />
          <input className="field" type="number" min={0} step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} />
        </div>
        <p className="text-xs text-ink/50">Duración (min) · Buffer · Precio (€)</p>
        <button type="submit" className="btn-primary w-full">
          Añadir
        </button>
      </form>

      <div className="space-y-2">
        {services.map((service) => (
          <div key={service.id} className="rounded-2xl bg-white/90 p-4 shadow-soft">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold">{service.name}</p>
                <p className="text-xs text-ink/60">
                  {service.duration_minutes}+{service.buffer_minutes} min ·{" "}
                  {(service.price_cents / 100).toFixed(2)} €
                </p>
              </div>
              <button
                type="button"
                className="text-xs font-semibold text-ink/50"
                onClick={() =>
                  void api
                    .adminPatchService(token, service.id, { is_active: !service.is_active })
                    .then(onChange)
                    .catch((err: unknown) =>
                      onError(err instanceof ApiError ? err.message : "No se pudo actualizar."),
                    )
                }
              >
                {service.is_active ? "Desactivar" : "Activar"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function SchedulesTab({
  token,
  staff,
  staffId,
  schedules,
  nicheLabel,
  onStaffChange,
  onReload,
  onError,
}: {
  token: string;
  staff: StaffAdmin[];
  staffId: string;
  schedules: WeeklySchedule[];
  nicheLabel: string;
  onStaffChange: (id: string) => void;
  onReload: () => Promise<void>;
  onError: (msg: string | null) => void;
}) {
  const [dayOfWeek, setDayOfWeek] = useState("0");
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("14:00");

  async function createSchedule(event: FormEvent) {
    event.preventDefault();
    if (!staffId) {
      return;
    }
    onError(null);
    try {
      await api.adminCreateSchedule(token, staffId, {
        day_of_week: Number(dayOfWeek),
        start_time: `${startTime}:00`,
        end_time: `${endTime}:00`,
      });
      await onReload();
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "No se pudo crear el horario.");
    }
  }

  return (
    <div className="space-y-4">
      <label className="block space-y-1 text-sm">
        <span>{nicheLabel}</span>
        <select className="field" value={staffId} onChange={(e) => onStaffChange(e.target.value)}>
          {staff.map((member) => (
            <option key={member.id} value={member.id}>
              {member.name}
            </option>
          ))}
        </select>
      </label>

      <form className="space-y-2 rounded-2xl border border-line bg-white/80 p-4" onSubmit={(e) => void createSchedule(e)}>
        <p className="text-sm font-semibold">Añadir turno</p>
        <select className="field" value={dayOfWeek} onChange={(e) => setDayOfWeek(e.target.value)}>
          {DAY_NAMES.map((name, idx) => (
            <option key={name} value={idx}>
              {name}
            </option>
          ))}
        </select>
        <div className="grid grid-cols-2 gap-2">
          <input className="field" type="time" value={startTime} onChange={(e) => setStartTime(e.target.value)} />
          <input className="field" type="time" value={endTime} onChange={(e) => setEndTime(e.target.value)} />
        </div>
        <button type="submit" className="btn-primary w-full">
          Guardar turno
        </button>
      </form>

      <div className="space-y-2">
        {schedules.map((row) => (
          <div key={row.id} className="flex items-center justify-between rounded-2xl bg-white/90 p-4 shadow-soft">
            <div>
              <p className="font-semibold">{DAY_NAMES[row.day_of_week]}</p>
              <p className="text-sm text-ink/60">
                {row.start_time.slice(0, 5)} – {row.end_time.slice(0, 5)}
              </p>
            </div>
            <button
              type="button"
              className="text-xs font-semibold text-red-700"
              onClick={() =>
                void api
                  .adminDeleteSchedule(token, row.id)
                  .then(onReload)
                  .catch((err: unknown) =>
                    onError(err instanceof ApiError ? err.message : "No se pudo eliminar."),
                  )
              }
            >
              Eliminar
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

function BrandTab({
  token,
  settings,
  onSaved,
  onError,
}: {
  token: string;
  settings: BusinessConfig;
  onSaved: (next: BusinessConfig) => void;
  onError: (msg: string | null) => void;
}) {
  const [form, setForm] = useState(settings);

  useEffect(() => {
    setForm(settings);
  }, [settings]);

  async function save(event: FormEvent) {
    event.preventDefault();
    onError(null);
    try {
      const next = await api.adminPatchSettings(token, {
        business_name: form.business_name,
        niche_label_staff: form.niche_label_staff,
        niche_label_service: form.niche_label_service,
        primary_color: form.primary_color,
        logo_url: form.logo_url,
        timezone: form.timezone,
        min_advance_hours: form.min_advance_hours,
        max_advance_days: form.max_advance_days,
        cancellation_limit_hours: form.cancellation_limit_hours,
        contact_phone: form.contact_phone,
        address: form.address,
      });
      onSaved(next);
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "No se pudo guardar la marca.");
    }
  }

  return (
    <form className="space-y-3 rounded-2xl bg-white/90 p-4 shadow-soft" onSubmit={(e) => void save(e)}>
      {(
        [
          ["business_name", "Nombre del negocio"],
          ["niche_label_service", "Etiqueta servicio"],
          ["niche_label_staff", "Etiqueta profesional"],
          ["primary_color", "Color primario"],
          ["logo_url", "URL del logo"],
          ["timezone", "Zona horaria"],
          ["address", "Dirección"],
          ["contact_phone", "Teléfono"],
        ] as const
      ).map(([key, label]) => (
        <label key={key} className="block space-y-1 text-sm">
          <span>{label}</span>
          <input
            className="field"
            value={form[key] ?? ""}
            onChange={(e) => setForm({ ...form, [key]: e.target.value })}
          />
        </label>
      ))}
      <div className="grid grid-cols-3 gap-2">
        <label className="block space-y-1 text-sm">
          <span>Antelación h</span>
          <input
            className="field"
            type="number"
            value={form.min_advance_hours}
            onChange={(e) => setForm({ ...form, min_advance_hours: Number(e.target.value) })}
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>Máx. días</span>
          <input
            className="field"
            type="number"
            value={form.max_advance_days}
            onChange={(e) => setForm({ ...form, max_advance_days: Number(e.target.value) })}
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>Cancel. h</span>
          <input
            className="field"
            type="number"
            value={form.cancellation_limit_hours}
            onChange={(e) =>
              setForm({ ...form, cancellation_limit_hours: Number(e.target.value) })
            }
          />
        </label>
      </div>
      <button type="submit" className="btn-primary w-full">
        Guardar marca
      </button>
    </form>
  );
}
