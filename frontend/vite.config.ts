import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // MapLibre starts its worker as a module.
  worker: { format: "es" },
  // The map library is large on its own.
  build: { chunkSizeWarningLimit: 1500 },
});
