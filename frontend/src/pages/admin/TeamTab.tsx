import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError, api } from "../../api/client";
import type { ServiceAdmin, StaffAdmin } from "../../api/types";

interface Props {
  token: string;
  staff: StaffAdmin[];
  services: ServiceAdmin[];
  nicheLabel: string;
  onChange: () => Promise<void>;
  onError: (msg: string | null) => void;
}

export default function TeamTab({
  token,
  staff,
  services,
  nicheLabel,
  onChange,
  onError,
}: Props) {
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
      <form
        className="space-y-2 rounded-2xl border border-line bg-white/80 p-4"
        onSubmit={(e) => void createMember(e)}
      >
        <p className="text-sm font-semibold">Nuevo {nicheLabel.toLowerCase()}</p>
        <input
          className="field"
          placeholder="Nombre"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="field"
          placeholder="Rol"
          value={role}
          onChange={(e) => setRole(e.target.value)}
        />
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
