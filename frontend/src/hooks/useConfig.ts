import { useEffect, useState } from "react";
import { ApiError, api } from "../api/client";
import type { BusinessConfig } from "../api/types";
import { applyBrandColor } from "../lib/brand";

interface ConfigState {
  config: BusinessConfig | null;
  loading: boolean;
  error: string | null;
}

export function useConfig(): ConfigState {
  const [state, setState] = useState<ConfigState>({
    config: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const config = await api.getConfig();
        if (cancelled) {
          return;
        }
        applyBrandColor(config.primary_color);
        document.title = config.business_name;
        setState({ config, loading: false, error: null });
      } catch (err) {
        if (cancelled) {
          return;
        }
        const message =
          err instanceof ApiError
            ? err.message
            : "No se pudo cargar la configuración del negocio.";
        setState({ config: null, loading: false, error: message });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
