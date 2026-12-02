import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  const base = env.VITE_BASE_PATH || "/";

  return {
  base,
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/health": "http://localhost:8000",
      "/whitelabel/api": {
        target: "http://localhost:8000",
        rewrite: (path) => path.replace(/^\/whitelabel/, ""),
      },
    },
  },
};
});
