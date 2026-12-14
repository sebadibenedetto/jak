import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo, Vite (puerto 5173) reenvía /api y /ws al backend (puerto 8000):
// así el navegador ve un único origen y la cookie de sesión funciona igual que en producción.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
