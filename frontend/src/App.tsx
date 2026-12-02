import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useConfig } from "./hooks/useConfig";
import AdminPage from "./pages/AdminPage";
import BookingPage from "./pages/BookingPage";
import ManageAppointmentPage from "./pages/ManageAppointmentPage";

function Shell({ children }: { children: ReactNode }) {
  return <div className="mx-auto min-h-screen w-full max-w-lg px-4 pb-10 pt-5">{children}</div>;
}

export default function App() {
  const { config, loading, error } = useConfig();

  if (loading) {
    return (
      <Shell>
        <p className="animate-fade pt-20 text-center text-sm text-ink/60">Cargando…</p>
      </Shell>
    );
  }

  if (error || !config) {
    return (
      <Shell>
        <p className="pt-20 text-center text-sm text-red-700">{error ?? "Error de configuración."}</p>
      </Shell>
    );
  }

  return (
    <Shell>
      <Routes>
        <Route path="/" element={<BookingPage config={config} />} />
        <Route path="/cita/:token" element={<ManageAppointmentPage config={config} />} />
        <Route path="/admin" element={<AdminPage config={config} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  );
}
