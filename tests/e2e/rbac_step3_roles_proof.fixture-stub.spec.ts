import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FIXTURES = path.resolve(__dirname, "../../docs/mockups/rbac_step3_proof/fixtures");
const SHOTS = path.resolve(__dirname, "../../docs/mockups/rbac_step3_proof");

function loadJson(name: string): unknown {
  return JSON.parse(fs.readFileSync(path.join(FIXTURES, name), "utf8"));
}

test.describe("RBAC Step 3 roles page proof (fixture stub — not integration proof)", () => {
  test.use({
    baseURL: process.env.RBAC_PROOF_BASE_URL ?? "http://rbacapi.truckerp.me:4173",
  });

  test.beforeEach(async ({ page }) => {
    const sessionBody = JSON.stringify({
      user_id: "proof-user-id",
      tenant_id: 1,
      tenant_slug: "rbacapi",
      role: "TENANT_ADMIN",
      roles: ["TENANT_ADMIN"],
      email: "rbac-api-admin@example.test",
    });
    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: sessionBody,
      });
    });
    await page.route("**/api/v1/auth/refresh", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: sessionBody });
    });
    await page.route("**/api/v1/public/tenant/**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ slug: "rbacapi", name: "RBAC Proof" }),
      });
    });
  });

  test("capture UI states from disposable API fixtures", async ({ page }) => {
    fs.mkdirSync(SHOTS, { recursive: true });

    await page.route("**/api/v1/admin/rbac/matrix", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(loadJson("matrix_empty.json")),
      });
    });
    await page.goto("/admin/roles");
    await page.waitForSelector("text=Set up default policies");
    await page.screenshot({ path: path.join(SHOTS, "01-empty-state.png"), fullPage: true });

    await page.unroute("**/api/v1/admin/rbac/matrix");
    await page.route("**/api/v1/admin/rbac/matrix", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(loadJson("matrix_populated.json")),
      });
    });
    await page.route("**/api/v1/admin/rbac/seed", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ created: ["Admin"] }),
      });
    });
    await page.reload();
    await page.waitForSelector("text=Roles & Permissions");
    await page.waitForSelector("text=Admin");
    await page.screenshot({ path: path.join(SHOTS, "02-after-seed.png"), fullPage: true });

    const dispatcherCol = page.locator('button[aria-label*="Dispatcher"][aria-label*="Click to change"]').first();
    await dispatcherCol.click();
    await page.locator('button:has-text("Review & save")').click();
    await page.waitForSelector("text=Review changes");
    await page.screenshot({ path: path.join(SHOTS, "03-review-and-save.png"), fullPage: true });
    await page.getByRole("button", { name: "Keep editing" }).click();

    await page.route("**/api/v1/admin/rbac/policies", async (route) => {
      if (route.request().method() === "POST") {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ id: 99, name: "Dispatcher copy" }),
        });
        return;
      }
      await route.continue();
    });
    await page.locator('button:has-text("Copy")').first().click();
    await page.waitForTimeout(800);

    const adminLocked = page.locator('button[aria-label*="Admin"][aria-label*="Locked."]').first();
    await expect(adminLocked).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS, "04-locked-admin-column.png"), fullPage: true });

    await page.route("**/api/v1/admin/rbac/audit**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(loadJson("audit.json")),
      });
    });
    await page.getByRole("button", { name: "Audit log" }).click();
    await page.waitForSelector("text=Audit log");
    await page.screenshot({ path: path.join(SHOTS, "05-audit-drawer.png"), fullPage: true });
    await page.getByRole("button", { name: "Close" }).first().click();

    await page.unroute("**/api/v1/admin/rbac/matrix");
    await page.route("**/api/v1/admin/rbac/matrix", async (route) => {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify(loadJson("not_installed.json")),
      });
    });
    await page.reload();
    await page.waitForSelector("text=Contact support");
    await page.screenshot({ path: path.join(SHOTS, "06-not-installed-503.png"), fullPage: true });
  });
});
