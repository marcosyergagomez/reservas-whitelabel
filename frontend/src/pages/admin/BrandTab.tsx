import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ApiError, api } from "../../api/client";
import type { BusinessConfig } from "../../api/types";

interface Props {
  token: string;
  settings: BusinessConfig;
  onSaved: (next: BusinessConfig) => void;
  onError: (msg: string | null) => void;
}

export default function BrandTab({ token, settings, onSaved, onError }: Props) {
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
