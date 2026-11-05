import { defineConfig, mergeConfig } from "vite";
import base from "./vite.config.ts";

const devPort = Number(process.env.VITE_DEV_PORT || 4173);

/** RBAC Step 3 Playwright proof only — subdomain Host + API proxy to local truckerp-api. */
export default mergeConfig(
  base,
  defineConfig({
    server: {
      port: devPort,
      strictPort: true,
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
  }),
);
