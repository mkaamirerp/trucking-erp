import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  timeout: 120_000,
  workers: 1,
  use: {
    baseURL: process.env.RBAC_PROOF_BASE_URL ?? "http://rbacapi.truckerp.me:4173",
    trace: "off",
    channel: process.env.RBAC_PROOF_BROWSER_CHANNEL ?? "chrome",
    launchOptions: {
      args: ["--host-resolver-rules=MAP rbacapi.truckerp.me 127.0.0.1, MAP rbacapinorbac.truckerp.me 127.0.0.1"],
    },
  },
});
