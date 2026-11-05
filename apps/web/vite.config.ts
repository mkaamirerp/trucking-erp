import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

/** Embedded at compile time so you can confirm the served bundle (see load detail footer). */
const UI_BUILD_ID = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
const devPort = Number(process.env.VITE_DEV_PORT || 5173);

export default defineConfig({
  define: {
    __UI_BUILD_ID__: JSON.stringify(UI_BUILD_ID),
  },
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
      "@repo-shared": path.resolve(__dirname, "../../shared"),
    },
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"],
  },
  server: {
    port: devPort,
    strictPort: false,
    /** Dev/preview proof on *.truckerp.me (Playwright host-resolver → localhost). */
    allowedHosts: [".truckerp.me", "rbacapi.truckerp.me", "rbacapinorbac.truckerp.me"],
    hmr: { host: "localhost", port: devPort, clientPort: devPort },
    proxy: {
      "/api": {
        target: process.env.API_PROXY_TARGET || "http://127.0.0.1:8000",
        changeOrigin: process.env.VITE_PROXY_CHANGE_ORIGIN !== "0",
        configure: (proxy) => {
          proxy.on("proxyReq", (proxyReq, req) => {
            const host = (req.headers.host || "").split(":")[0];
            if (host && process.env.VITE_PROXY_PRESERVE_HOST === "1") {
              proxyReq.setHeader("host", host);
            }
          });
        },
      },
    },
  },
});
