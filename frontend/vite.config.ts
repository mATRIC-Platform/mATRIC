// frontend/vite.config.ts
import react from "@vitejs/plugin-react-swc"
import legacy from "@vitejs/plugin-legacy"
import { defineConfig } from "vite"
import { TanStackRouterVite } from "@tanstack/router-vite-plugin"
import dotenv from "dotenv"

dotenv.config()

// VITE_API_URL, VITE_MAPBOX_TOKEN and VITE_MAPBOX_STYLE are read by the
// application through import.meta.env, which Vite populates from the
// environment at build time. Nothing needs redefining here.
const port = parseInt(process.env.VITE_PORT || "5173", 10)
const useLegacy = process.env.VITE_USE_LEGACY === "true"

export default defineConfig({
  plugins: [
    react(),
    useLegacy &&
      legacy({
        targets: ["defaults", "not IE 11"],
      }),
    TanStackRouterVite(),
  ].filter(Boolean),
  server: {
    host: true,
    port,
  },
  build: {
    sourcemap: process.env.VITE_SOURCEMAP === "true",
    outDir: process.env.VITE_OUT_DIR || "dist",
  },
})