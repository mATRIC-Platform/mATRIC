/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react-swc"
import { defineConfig } from "vite"

/**
 * Test configuration for the mATRIC frontend.
 *
 * Vitest is used rather than Jest because the application is built with Vite
 * and reads configuration through import.meta.env, which Jest cannot parse.
 * Environment values are supplied here so that components depending on them
 * can be rendered in tests.
 */
export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./__tests__/support/setup.ts"],
    // Rendering is slow when the repository sits on a mounted Windows drive,
    // so the per test allowance is well above the default five seconds.
    testTimeout: 30000,
    include: ["__tests__/**/*.test.{ts,tsx}"],
    env: {
      VITE_API_URL: "http://localhost:8888",
      VITE_MAPBOX_TOKEN: "test-token",
      VITE_MAPBOX_STYLE: "mapbox://styles/test",
    },
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: [
        "src/**/*.d.ts",
        "src/client/**",
        "src/routeTree.gen.ts",
        "src/main.tsx",
      ],
      // Set just below the figure at the time of writing, so that a genuine
      // regression fails the run without a percentage point of noise doing so.
      thresholds: {
        statements: 60,
        branches: 55,
        functions: 50,
        lines: 60,
      },
    },
  },
})
