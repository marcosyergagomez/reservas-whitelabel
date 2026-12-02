import type {
  AdminAppointment,
  AdminTokenResponse,
  AppointmentCreatePayload,
  AppointmentCreated,
  AppointmentPublic,
  AppointmentReschedulePayload,
  AppointmentStatus,
  AvailabilityResponse,
  BusinessConfig,
  Service,
  ServiceAdmin,
  Staff,
  StaffAdmin,
  WeeklySchedule,
} from "./types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseError(response: Response): Promise<ApiError> {
  let message = "Ha ocurrido un error. Inténtalo de nuevo.";
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.trim()) {
      message = body.detail;
    }
  } catch {
    // keep default message
  }
  return new ApiError(response.status, message);
}

/** Prefix /api calls with Vite base (e.g. /whitelabel/api when hosted under a path). */
function resolveApiPath(path: string): string {
  if (!path.startsWith("/api")) {
    return path;
  }
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  return `${base}${path}`;
}

async function request<T>(
  path: string,
  init?: RequestInit & { token?: string },
): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (init?.token) {
    headers.set("Authorization", `Bearer ${init.token}`);
  }

  const response = await fetch(resolveApiPath(path), { ...init, headers });
  if (!response.ok) {
    throw await parseError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  getConfig: () => request<BusinessConfig>("/api/config"),

  listServices: () => request<Service[]>("/api/services"),

  listStaff: (serviceId?: string) => {
    const query = serviceId ? `?service_id=${encodeURIComponent(serviceId)}` : "";
    return request<Staff[]>(`/api/staff${query}`);
  },

  getAvailability: (params: {
    serviceId: string;
    date: string;
    staffId?: string | null;
  }) => {
    const search = new URLSearchParams({
      service_id: params.serviceId,
      date: params.date,
    });
    if (params.staffId) {
      search.set("staff_id", params.staffId);
    }
    return request<AvailabilityResponse>(`/api/availability?${search}`);
  },

  createAppointment: (payload: AppointmentCreatePayload) =>
    request<AppointmentCreated>("/api/appointments", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getManagedAppointment: (token: string) =>
    request<AppointmentCreated>(`/api/appointments/manage/${token}`),

  cancelManagedAppointment: (token: string) =>
    request<AppointmentPublic>(`/api/appointments/manage/${token}/cancel`, {
      method: "POST",
    }),

  rescheduleManagedAppointment: (token: string, payload: AppointmentReschedulePayload) =>
    request<AppointmentCreated>(`/api/appointments/manage/${token}/reschedule`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  adminLogin: (password: string) =>
    request<AdminTokenResponse>("/api/admin/login", {
      method: "POST",
      body: JSON.stringify({ password }),
    }),

  adminDemoLogin: () =>
    request<AdminTokenResponse>("/api/admin/demo-login", { method: "POST" }),

  adminAppointments: (
    token: string,
    params: { from: string; to: string; staffId?: string },
  ) => {
    const search = new URLSearchParams({
      from: params.from,
      to: params.to,
    });
    if (params.staffId) {
      search.set("staff_id", params.staffId);
    }
    return request<AdminAppointment[]>(`/api/admin/appointments?${search}`, {
      token,
    });
  },

  adminPatchStatus: (token: string, id: string, status: AppointmentStatus) =>
    request<AdminAppointment>(`/api/admin/appointments/${id}/status`, {
      method: "PATCH",
      token,
      body: JSON.stringify({ status }),
    }),

  adminCreateBlock: (
    token: string,
    body: {
      staff_id: string | null;
      start_at: string;
      end_at: string;
      reason?: string | null;
    },
  ) =>
    request("/api/admin/blocks", {
      method: "POST",
      token,
      body: JSON.stringify(body),
    }),

  adminListServices: (token: string) =>
    request<ServiceAdmin[]>("/api/admin/services", { token }),

  adminCreateService: (
    token: string,
    body: {
      name: string;
      description?: string | null;
      duration_minutes: number;
      buffer_minutes: number;
      price_cents: number;
      is_active: boolean;
    },
  ) =>
    request<ServiceAdmin>("/api/admin/services", {
      method: "POST",
      token,
      body: JSON.stringify(body),
    }),

  adminPatchService: (
    token: string,
    id: string,
    body: Partial<{
      name: string;
      description: string | null;
      duration_minutes: number;
      buffer_minutes: number;
      price_cents: number;
      is_active: boolean;
    }>,
  ) =>
    request<ServiceAdmin>(`/api/admin/services/${id}`, {
      method: "PATCH",
      token,
      body: JSON.stringify(body),
    }),

  adminListStaff: (token: string) =>
    request<StaffAdmin[]>("/api/admin/staff", { token }),

  adminCreateStaff: (
    token: string,
    body: {
      name: string;
      role_title: string;
      email?: string | null;
      is_active: boolean;
      service_ids: string[];
    },
  ) =>
    request<StaffAdmin>("/api/admin/staff", {
      method: "POST",
      token,
      body: JSON.stringify(body),
    }),

  adminPatchStaff: (
    token: string,
    id: string,
    body: Partial<{
      name: string;
      role_title: string;
      email: string | null;
      is_active: boolean;
      service_ids: string[];
    }>,
  ) =>
    request<StaffAdmin>(`/api/admin/staff/${id}`, {
      method: "PATCH",
      token,
      body: JSON.stringify(body),
    }),

  adminListSchedules: (token: string, staffId: string) =>
    request<WeeklySchedule[]>(`/api/admin/staff/${staffId}/schedules`, { token }),

  adminCreateSchedule: (
    token: string,
    staffId: string,
    body: { day_of_week: number; start_time: string; end_time: string },
  ) =>
    request<WeeklySchedule>(`/api/admin/staff/${staffId}/schedules`, {
      method: "POST",
      token,
      body: JSON.stringify(body),
    }),

  adminPatchSchedule: (
    token: string,
    scheduleId: string,
    body: Partial<{ day_of_week: number; start_time: string; end_time: string }>,
  ) =>
    request<WeeklySchedule>(`/api/admin/schedules/${scheduleId}`, {
      method: "PATCH",
      token,
      body: JSON.stringify(body),
    }),

  adminDeleteSchedule: (token: string, scheduleId: string) =>
    request<void>(`/api/admin/schedules/${scheduleId}`, {
      method: "DELETE",
      token,
    }),

  adminGetSettings: (token: string) =>
    request<BusinessConfig>("/api/admin/settings", { token }),

  adminPatchSettings: (
    token: string,
    body: Partial<{
      business_name: string;
      niche_label_staff: string;
      niche_label_service: string;
      primary_color: string;
      logo_url: string | null;
      timezone: string;
      min_advance_hours: number;
      max_advance_days: number;
      cancellation_limit_hours: number;
      contact_phone: string | null;
      address: string | null;
    }>,
  ) =>
    request<BusinessConfig>("/api/admin/settings", {
      method: "PATCH",
      token,
      body: JSON.stringify(body),
    }),
};
