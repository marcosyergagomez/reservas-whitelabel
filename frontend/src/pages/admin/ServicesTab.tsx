import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError, api } from "../../api/client";
import type { ServiceAdmin } from "../../api/types";

interface Props {
  token: string;
  services: ServiceAdmin[];
  nicheLabel: string;
  onChange: () => Promise<void>;
  onError: (msg: string | null) => void;
}

export default function ServicesTab({
  token,
  services,
  nicheLabel,
  onChange,
  onError,
}: Props) {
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
      <form
        className="space-y-2 rounded-2xl border border-line bg-white/80 p-4"
        onSubmit={(e) => void createService(e)}
      >
        <p className="text-sm font-semibold">Nuevo {nicheLabel.toLowerCase()}</p>
        <input
          className="field"
          placeholder="Nombre"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <div className="grid grid-cols-3 gap-2">
          <input
            className="field"
            type="number"
            min={5}
            value={duration}
            onChange={(e) => setDuration(e.target.value)}
          />
          <input
            className="field"
            type="number"
            min={0}
            value={buffer}
            onChange={(e) => setBuffer(e.target.value)}
          />
          <input
            className="field"
            type="number"
            min={0}
            step="0.01"
            value={price}
            onChange={(e) => setPrice(e.target.value)}
          />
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
