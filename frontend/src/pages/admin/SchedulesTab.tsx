import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError, api } from "../../api/client";
import type { StaffAdmin, WeeklySchedule } from "../../api/types";

const DAY_NAMES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

interface Props {
  token: string;
  staff: StaffAdmin[];
  staffId: string;
  schedules: WeeklySchedule[];
  nicheLabel: string;
  onStaffChange: (id: string) => void;
  onReload: () => Promise<void>;
  onError: (msg: string | null) => void;
}

export default function SchedulesTab({
  token,
  staff,
  staffId,
  schedules,
  nicheLabel,
  onStaffChange,
  onReload,
  onError,
}: Props) {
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

      <form
        className="space-y-2 rounded-2xl border border-line bg-white/80 p-4"
        onSubmit={(e) => void createSchedule(e)}
      >
        <p className="text-sm font-semibold">Añadir turno</p>
        <select className="field" value={dayOfWeek} onChange={(e) => setDayOfWeek(e.target.value)}>
          {DAY_NAMES.map((name, idx) => (
            <option key={name} value={idx}>
              {name}
            </option>
          ))}
        </select>
        <div className="grid grid-cols-2 gap-2">
          <input
            className="field"
            type="time"
            value={startTime}
            onChange={(e) => setStartTime(e.target.value)}
          />
          <input
            className="field"
            type="time"
            value={endTime}
            onChange={(e) => setEndTime(e.target.value)}
          />
        </div>
        <button type="submit" className="btn-primary w-full">
          Guardar turno
        </button>
      </form>

      <div className="space-y-2">
        {schedules.map((row) => (
          <div
            key={row.id}
            className="flex items-center justify-between rounded-2xl bg-white/90 p-4 shadow-soft"
          >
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
