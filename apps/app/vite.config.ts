import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: process.env.COPILOT_RAG_ENGINE_URL ?? "http://127.0.0.1:8791",
        changeOrigin: true,
        configure(proxy) {
          proxy.on("proxyReq", (request) => {
            // The loopback engine validates Origin against its own port. The
            // browser only talks to Vite; this header is set by our dev proxy,
            // never by untrusted browser code, because Vite is same-origin.
            const target = new URL(process.env.COPILOT_RAG_ENGINE_URL ?? "http://127.0.0.1:8791");
            request.setHeader("origin", target.origin);
          });
        },
      },
    },
  },
  build: {
    target: "es2022",
    sourcemap: false,
    chunkSizeWarningLimit: 1500,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts",
    css: true,
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
