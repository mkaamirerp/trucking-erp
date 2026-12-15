// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const sub = (state: string, extra: object = {}) => ({
  exists: true, status: "TRIAL_ACTIVE", package_code: "PRO", trial_started_at: null, trial_ends_at: "2027-01-10T12:00:00+00:00",
  trial_days_left: 20, trial_expired: false, catalogue_version_id: null, internal_grant: null, billing_state: state, ...extra,
});
const demo = { tenant_id: 1, account_no: "T00001", name: "Demo Freight Ltd", slug: "demo",
  subscription: sub("internal", { internal_grant: { id: 1, kind: "INTERNAL_NON_BILLABLE", reason: "r", review_by: "2027-06-15", review_overdue: false } }) };
const acme = { tenant_id: 12, account_no: "T00012", name: "Northline Freight", slug: "northline", subscription: sub("trial") };
const tenantRow = { id: 1, name: "Demo Freight Ltd", slug: "demo", status: "ACTIVE", account_no: "T00001", db_status: "READY", owner_email: "o@x.ca", created_at: "2026-11-21T00:00:00Z" };

const jsonCalls: string[] = [];
vi.mock("../lib/platformAdminFetch", () => ({
  PlatformAdminUnauthorizedError: class extends Error {},
  hasPlatformAdminCredentials: () => true,
  platformAdminFetch: vi.fn(async () => new Response("{}")),
  platformAdminJson: vi.fn(async (path: string) => {
    jsonCalls.push(path);
    if (path === "/platform/tenants") return [tenantRow, { ...tenantRow, id: 12, slug: "northline", name: "Northline Freight", account_no: "T00012" }];
    if (path === "/platform/tenants/1") return tenantRow;
    if (path === "/platform/billing/accounts") return [demo, acme];
    if (path === "/platform/billing/tenants/1") return { ...demo, grants: [], audit: [] };
    if (path.endsWith("/account")) return { tenant_id: 1, account_no: "T00001", terms: null, terms_history: [], invoices: [], payments: [], balance_due_cents: 0, credit_cents: 0, grace_days: 7, subscription: demo.subscription };
    return {};
  }),
}));
vi.mock("../components/PlatformShellLayout", () => ({ signalPlatformAdminUnauthorized: vi.fn() }));
vi.mock("../components/PlatformUnlockLoginForm", () => ({ default: () => <div data-testid="unlock-form" /> }));

let root: Root | null = null;
afterEach(() => { act(() => root?.unmount()); root = null; document.body.innerHTML = ""; jsonCalls.length = 0; });

async function mount(path: string, el: React.ReactNode, route: string) {
  const host = document.createElement("div"); document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => { root!.render(<MemoryRouter initialEntries={[path]}><Routes><Route path={route} element={el} /></Routes></MemoryRouter>); });
  return host;
}
const setValue = (el: HTMLInputElement, v: string) => {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(el, v);
  el.dispatchEvent(new Event("input", { bubbles: true }));
};

it("tenants list: no ID column; Account links to billing, Company links to the tenant page; search finds by account number", async () => {
  const { default: Page } = await import("./PlatformTenantsPage");
  const host = await mount("/platform/tenants", <Page />, "/platform/tenants");
  const heads = [...host.querySelectorAll("th")].map((h) => h.textContent);
  expect(heads).toEqual(["Account", "Slug", "Company", "Owner email", "Status", "Created", "DB", "Sign-in"]);
  const links = [...host.querySelectorAll("tbody tr:first-child a")].map((a) => [a.textContent, a.getAttribute("href")]);
  expect(links).toContainEqual(["T00001", "/platform/billing/accounts/1"]);
  expect(links).toContainEqual(["Demo Freight Ltd", "/platform/tenants/1"]);
  expect(host.querySelector("tbody tr:first-child td:nth-child(2) a")).toBeNull();          // slug is plain text now
  expect(host.textContent).toContain("T00001"); expect(host.textContent).toContain("T00012");
  await act(async () => { setValue(host.querySelector("input[type=search]") as HTMLInputElement, "T00012"); });
  expect(host.textContent).toContain("northline"); expect(host.textContent).not.toContain("T00001");
});

it("tenant page shows the one billing line and no longer carries the Subscription panel", async () => {
  const { default: Page } = await import("./PlatformTenantDetailPage");
  const host = await mount("/platform/tenants/1", <Page />, "/platform/tenants/:id");
  const line = host.querySelector("[data-testid=tenant-billing-line]")!;
  expect(line.textContent).toContain("Billing account T00001");
  expect(line.textContent).toContain("internal");
  const link = line.querySelector("a")!;
  expect(link.textContent).toContain("Open billing account");
  expect(link.getAttribute("href")).toBe("/platform/billing/accounts/1");
  expect(host.querySelector("[data-testid=tenant-billing]")).toBeNull();               // the Subscription panel is gone from this page
  expect(host.textContent).not.toContain("Internal non-billable grant");
});

it("Billing overview lists every company with its account number linking to the account page", async () => {
  const { default: Page } = await import("./PlatformBillingPage");
  const host = await mount("/platform/billing", <Page />, "/platform/billing");
  expect(host.querySelector("h1")!.textContent).toBe("Billing");
  expect(host.textContent).toContain("Overview");
  expect([...host.querySelectorAll("th")].map((h) => h.textContent)).toEqual(
    ["Account", "Company", "Package chosen at signup", "Status", "Trial ends or grant review date"]);
  const links = [...host.querySelectorAll("tbody a")].map((a) => [a.textContent, a.getAttribute("href")]);
  expect(links).toEqual([["T00001", "/platform/billing/accounts/1"], ["T00012", "/platform/billing/accounts/12"]]);
  const cells = [...host.querySelectorAll("tbody tr")].map((r) => [...r.querySelectorAll("td")].map((c) => c.textContent));
  expect(cells[0]).toEqual(["T00001", "Demo Freight Ltd", "PRO", "internal", "review by 2027-06-15"]);
  expect(cells[1]).toEqual(["T00012", "Northline Freight", "PRO", "trial", "2027-01-10"]);
});

it("billing account page has the header, the link to the technical page and the Subscription panel", async () => {
  const { default: Page } = await import("./PlatformBillingAccountPage");
  const host = await mount("/platform/billing/accounts/1", <Page />, "/platform/billing/accounts/:tenantId");
  expect(host.querySelector("h1")!.textContent).toBe("Account T00001");
  expect(host.textContent).toContain("← Billing");
  expect(host.textContent).toContain("Demo Freight Ltd · demo ·");
  const tech = [...host.querySelectorAll("a")].find((a) => a.textContent === "Tenant 1 technical page")!;
  expect(tech.getAttribute("href")).toBe("/platform/tenants/1");
  expect(host.querySelector("[data-testid=tenant-billing]")).not.toBeNull();          // the panel lives here now
  // the page and the panel share ONE load: a single request for this company, not two
  expect(jsonCalls.filter((p) => p === "/platform/billing/tenants/1")).toHaveLength(1);
});
