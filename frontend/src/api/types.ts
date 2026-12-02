export type AppointmentStatus =
  | "confirmed"
  | "cancelled"
  | "completed"
  | "no_show";

export interface BusinessConfig {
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
  demo_mode: boolean;
}

export interface Service {
  id: string;
  name: string;
  description: string | null;
  duration_minutes: number;
  buffer_minutes: number;
  price_cents: number;
}

export interface Staff {
  id: string;
  name: string;
  role_title: string;
  avatar_url: string | null;
}

export interface AvailabilitySlot {
  start_at: string;
  end_at: string;
  staff_id: string;
}

export interface AvailabilityResponse {
  date: string;
  timezone: string;
  slots: AvailabilitySlot[];
}

export interface AppointmentPublic {
  id: string;
  service_id: string;
  service_name: string;
  staff_id: string;
  staff_name: string;
  client_name: string;
  client_email: string;
  client_phone: string;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  notes: string | null;
  timezone: string;
  manage_url: string | null;
}

export interface AppointmentCreated extends AppointmentPublic {
  cancel_token: string;
  email_sent: boolean;
}

export interface AppointmentCreatePayload {
  service_id: string;
  staff_id: string | null;
  start_at: string;
  client_name: string;
  client_email: string;
  client_phone: string;
  notes?: string | null;
}

export interface AppointmentReschedulePayload {
  start_at: string;
  staff_id: string | null;
}

export interface AdminTokenResponse {
  access_token: string;
  token_type: string;
}

export interface AdminAppointment {
  id: string;
  service_id: string;
  service_name: string;
  staff_id: string;
  staff_name: string;
  client_name: string;
  client_email: string;
  client_phone: string;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  notes: string | null;
  timezone: string;
}

export interface ServiceAdmin extends Service {
  is_active: boolean;
}

export interface StaffAdmin {
  id: string;
  name: string;
  role_title: string;
  avatar_url: string | null;
  email: string | null;
  is_active: boolean;
  service_ids: string[];
}

export interface WeeklySchedule {
  id: string;
  staff_id: string;
  day_of_week: number;
  start_time: string;
  end_time: string;
}

export interface ApiErrorBody {
  detail?: string;
}
