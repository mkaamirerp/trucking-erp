/**
 * RBAC Step 3 Part B — real backend proof (disposable DB, real login, no page.route mocks).
 *
 * Run via: python scripts/rbac_step3_proof_run.py
 * (starts disposable tenants, vite preview :4173, then this spec)
 */
import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.resolve(__dirname, "../../docs/mockups/rbac_step3_proof");
const PROOF_ENV = path.join(SHOTS, "proof_env.json");
const API_LOG = path.join(SHOTS, "proof_api_log.json");

type ProofEnv = {
  admin_email: string;
  admin_password: string;
  home_slug: string;
  norbac_slug: string;
};

function loadEnv(): ProofEnv {
  const raw = fs.readFileSync(PROOF_ENV, "utf8");
  return JSON.parse(raw) as ProofEnv;
}

async function loginTenantAdmin(
  page: import("@playwright/test").Page,
  slug: string,
  env: ProofEnv,
) {
  const base = process.env.RBAC_PROOF_BASE_URL ?? `http://${slug}.truckerp.me:4173`;
  const origin = new URL(base);
  origin.hostname = `${slug}.truckerp.me`;
  const loginUrl = `${origin.origin}/login`;

  await page.goto(loginUrl);
  await page.getByPlaceholder("admin@company.com").waitFor({ timeout: 60_000 });
  const loginResp = page.waitForResponse(
    (r) => r.url().includes("/api/v1/auth/login") && r.request().method() === "POST",
    { timeout: 120_000 },
  );
  await page.getByPlaceholder("admin@company.com").fill(env.admin_email);
  await page.getByPlaceholder("••••••••").fill(env.admin_password);
  await page.getByRole("button", { name: /sign in/i }).click();
  const resp = await loginResp;
  expect(resp.status()).toBe(200);
  await page.waitForURL((url) => url.pathname.includes("/dashboard"), { timeout: 120_000 });
  await page.goto(`${origin.origin}/admin/roles`, { waitUntil: "domcontentloaded" });
}

test.describe("RBAC Step 3 roles page — integration proof", () => {
  test.use({
    baseURL: process.env.RBAC_PROOF_BASE_URL ?? "http://rbacapi.truckerp.me:4173",
  });

  test("real API capture", async ({ page }) => {
    test.setTimeout(300_000);
    fs.mkdirSync(SHOTS, { recursive: true });
    const env = loadEnv();
    const apiLog: Record<string, unknown> = {};

    await loginTenantAdmin(page, env.home_slug, env);
    await page.waitForSelector("text=Set up default policies", { timeout: 120_000 });
    await page.screenshot({ path: path.join(SHOTS, "01-empty-state.png"), fullPage: true });

    const seedResp = page.waitForResponse(
      (r) => r.url().includes("/api/v1/admin/rbac/seed") && r.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Set up default policies" }).click();
    expect((await seedResp).status()).toBe(200);
    await page.waitForSelector("text=Dispatcher");
    await page.screenshot({ path: path.join(SHOTS, "02-after-seed.png"), fullPage: true });

    const dispatcherCol = page.locator("th").filter({ hasText: "Dispatcher" }).first();
    const [copyResp] = await Promise.all([
      page.waitForResponse(
        (r) => r.url().includes("/api/v1/admin/rbac/policies") && r.request().method() === "POST",
      ),
      dispatcherCol.getByRole("button", { name: "Copy" }).click(),
    ]);
    expect(copyResp.status()).toBe(200);
    const copyBody = (await copyResp.json()) as { name: string; id: number };
    expect(copyBody.name).toMatch(/Dispatcher copy/i);
    await page.waitForSelector(`text=${copyBody.name}`);

    const ratesButton = page
      .locator(`button[aria-label*="Rates"][aria-label*="${copyBody.name}"][aria-label*="Click to change"]`)
      .first();
    await expect(ratesButton).toBeVisible();
    await ratesButton.click();

    await page.getByRole("button", { name: "Review & save" }).click();
    await page.waitForSelector("text=Review changes");
    await page.screenshot({ path: path.join(SHOTS, "03-review-and-save.png"), fullPage: true });

    const putReqPromise = page.waitForRequest(
      (r) => /\/api\/v1\/admin\/rbac\/policies\/\d+/.test(r.url()) && r.method() === "PUT",
    );
    const putRespPromise = page.waitForResponse(
      (r) => /\/api\/v1\/admin\/rbac\/policies\/\d+/.test(r.url()) && r.request().method() === "PUT",
    );
    const matrixAfterSavePromise = page.waitForResponse(
      (r) => r.url().includes("/api/v1/admin/rbac/matrix") && r.request().method() === "GET",
    );
    await page.getByRole("button", { name: "Save changes" }).click();
    const putReq = await putReqPromise;
    const putResp = await putRespPromise;
    expect(putResp.status()).toBe(200);
    apiLog.put_save_request = putReq.postDataJSON();
    apiLog.put_save_response = await putResp.json();
    await matrixAfterSavePromise;
    const matrixReload = page.waitForResponse(
      (r) => r.url().includes("/api/v1/admin/rbac/matrix") && r.request().method() === "GET",
    );
    await page.reload();
    const matrixResp = await matrixReload;
    expect(matrixResp.status()).toBe(200);
    apiLog.matrix_after_reload = await matrixResp.json();
    fs.writeFileSync(API_LOG, JSON.stringify(apiLog, null, 2));

    const copyPolicy = (
      apiLog.matrix_after_reload as { policies: { name: string; cells: Record<string, string> }[] }
    ).policies.find((p) => p.name === copyBody.name);
    const putCells = (apiLog.put_save_request as { cells?: Record<string, string> })?.cells ?? {};
    const changedKey = Object.keys(putCells)[0];
    expect(changedKey).toBeTruthy();
    expect(copyPolicy?.cells?.[changedKey!]).toBe(putCells[changedKey!]);
    await page.screenshot({ path: path.join(SHOTS, "07-after-reload-saved-edit.png"), fullPage: true });

    const adminLocked = page.locator('button[aria-label*="Admin"][aria-label*="Locked."]').first();
    await expect(adminLocked).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS, "04-locked-admin-column.png"), fullPage: true });

    await page.getByRole("button", { name: "Audit log" }).click();
    await page.waitForSelector("text=Audit log");
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(SHOTS, "05-audit-drawer.png"), fullPage: true });
    await page.getByRole("button", { name: "Close" }).first().click();

    await page.context().clearCookies();
    await loginTenantAdmin(page, env.norbac_slug, env);
    await page.waitForSelector("text=Contact support", { timeout: 120_000 });
    await page.screenshot({ path: path.join(SHOTS, "06-not-installed-503.png"), fullPage: true });
  });
});
