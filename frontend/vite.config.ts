import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// In development the API runs on :8000 (python -m linkage serve); in production FastAPI serves dist/ itself.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        // Libraries that rarely change get their own files, so a release that only touches the app keeps them cached in the browser.
        manualChunks(id) {
          if (!id.includes("node_modules")) return undefined;
          if (/react-router|@remix-run/.test(id)) return "router";
          if (/@radix-ui|sonner|lucide-react|class-variance-authority|tailwind-merge|clsx/.test(id)) return "ui-kit";
          if (/@tanstack/.test(id)) return "query";
          if (/react-dom|scheduler|node_modules[\\/]react[\\/]/.test(id)) return "react";
          return undefined;
        },
      },
    },
  },
  test: { exclude: ["e2e/**", "node_modules/**", "dist/**"], environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
  server: {
    proxy: { "/v1": "http://127.0.0.1:8000", "/health": "http://127.0.0.1:8000", "/version": "http://127.0.0.1:8000" },
  },
});
