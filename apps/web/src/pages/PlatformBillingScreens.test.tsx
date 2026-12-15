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

const CO = (o: object) => ({ tenant_id: 1, account_no: "T00001", name: "Demo Freight Ltd", slug: "demo", state: "internal", package: null, interval: null, units: null, seats: null,
  monthly_cents: 0, paid_through: null, grace_ends_at: null, trial_ends_at: null, review_by: "2027-06-15", balance_cents: 0, credit_cents: 0, pays_by: null, cancel_at: null, sub_status: "TRIAL_ACTIVE", ...o });
const OV = {
  as_of: "2026-12-15", currency: "CAD",
  kpis: { mrr_healthy_cents: 23400, mrr_risk_cents: 12300, mrr_healthy_companies: 2, mrr_risk_past_due: 1, mrr_risk_restricted: 0, received_month_cents: 31979, received_month_entries: 3, open_balance_cents: 13899, open_invoices: 1, trials: 1 },
  aging: [{ key: "current", label: "Current", companies: [], cents: 0 }, { key: "1-30", label: "1–30", companies: ["Atlantic Reefer Co."], cents: 13899 },
    { key: "31-60", label: "31–60", companies: [], cents: 0 }, { key: "61-90", label: "61–90", companies: [], cents: 0 }, { key: "91+", label: "91+", companies: [], cents: 0 }],
  trials: [{ tenant_id: 12, account_no: "T00012", name: "Northline Freight", ends: "2026-12-24", grace_ends: "2127-01-01", state: "trial", package: "PRO", has_terms: false }],
  renewals: [{ tenant_id: 5, account_no: "T00005", name: "Crossbay Logistics Ltd.", date: "2027-01-06", cancelling: false, cents: 11250, method: "ETRANSFER" }],
  companies: [CO({}), CO({ tenant_id: 9, account_no: "T00009", name: "Atlantic Reefer Co.", slug: "atlanticreefer", state: "past_due", package: "PRO", interval: "MONTHLY", units: 7, seats: 5, monthly_cents: 12300,
    paid_through: "2026-12-12", grace_ends_at: "2026-12-19", balance_cents: 13899, pays_by: "ETRANSFER", sub_status: "ACTIVE" }),
    CO({ tenant_id: 12, account_no: "T00012", name: "Northline Freight", slug: "northline", state: "trial", package: "PRO", trial_ends_at: "2026-12-24T12:00:00+00:00", review_by: null })],
  counts: { internal: 1, past_due: 1, trial: 1 },
  queue: [{ severity: 2, kind: "overdue", tenant_id: 9, account_no: "T00009", company: "Atlantic Reefer Co.", text: "INV-2026-000010: $138.99 was due 2026-12-12 (3 days late)", cta: "Record payment", href: "/platform/billing/payments/new?tenant=9" }],
  settings: { auto_invoice: false, invoice_lead_days: 7, default_due_days: 7, emails_enabled: false, updated_by: null, updated_at: null },
};
const ACC = { tenant_id: 9, account_no: "T00009", name: "Atlantic Reefer Co.", slug: "atlanticreefer",
  terms: { id: 1, package_code: "PRO", billing_interval: "MONTHLY", base_cents: 12300, price_source: "CUSTOM", units: 7, seats: 5, discount_bps: 0, discount_cents: 0, tax_rate_bps: 1300, tax_label: "HST 13% (ON)",
    note: null, reason: "r", created_by: "o", created_at: "2026-11-12", discount_total_cents: 0, net_cents: 12300, tax_cents: 1599, total_cents: 13899 },
  terms_history: [], balance_due_cents: 13899, credit_cents: 0, grace_days: 7, cancel_at: null, activated_at: "2026-11-12T00:00:00Z", customer_since: "2026-10-29T00:00:00Z", last_method: "ETRANSFER",
  contact: { name: "Dana Whitfield", email: "dana@atlanticreefer.example", email_verified: true, phone: "902-555-0148", address: "48 Water St, Halifax, NS" },
  invoices: [{ id: 10, invoice_no: "INV-2026-000010", period_start: "2026-12-12", period_end: "2027-01-12", lines: [{ description: "TruckERP Pro plan, monthly (2026-12-12 to 2027-01-11)", detail: "7 trucks", qty: 1, unit_cents: 12300, amount_cents: 12300 }],
    subtotal_cents: 12300, discount_cents: 0, tax_cents: 1599, tax_label: "HST 13% (ON)", total_cents: 13899, paid_cents: 0, credited_cents: 0, due_cents: 13899, currency: "CAD", status: "ISSUED", issued_at: "2026-12-05T00:00:00Z", due_on: "2026-12-12", issued_by: "o", voided_at: null, voided_by: null, void_reason: null }],
  payments: [{ id: 3, kind: "PAYMENT", method: "ETRANSFER", amount_cents: 13899, received_on: "2026-11-15", payer: "ATLANTIC REEFER CO", reference: "CA7D2P5Q1", note: null, recorded_by: "o", created_at: "2026-11-15", reverses_payment_id: null, reverse_reason: null, reversed_by_id: null }],
  credit_notes: [], history: [{ at: "2026-12-05T00:00:00Z", action: "invoice.issued", actor: "o@x.ca", detail: { no: "INV-2026-000010", total_cents: 13899 } }],
  notices: [{ at: "2026-12-09T00:00:00Z", kind: "due_soon", to: "dana@atlanticreefer.example", subject: "Invoice INV-2026-000010 is due soon", status: "SENT", error: null }],
  subscription: sub("past_due", { status: "ACTIVE", access_through: "2026-12-12", grace_ends_at: "2026-12-19" }) };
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
    if (path === "/platform/billing/overview") return OV;
    if (path === "/platform/billing/tenants/9/account") return ACC;
    if (path === "/platform/billing/tenants/9") return { ...acme, tenant_id: 9, grants: [], audit: [] };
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

it("Billing overview follows the mockup: cards, needs-you strip, aging, trials, renewals and a filterable company list", async () => {
  const { default: Page } = await import("./PlatformBillingPage");
  const host = await mount("/platform/billing", <Page />, "/platform/billing");
  expect(host.querySelector("h1")!.textContent).toBe("Billing");
  const kpis = [...host.querySelectorAll("[data-testid=kpi]")].map((k) => k.textContent);
  expect(kpis).toHaveLength(5);
  expect(kpis[0]).toContain("$234.00"); expect(kpis[1]).toContain("$123.00"); expect(kpis[1]).toContain("1 past due"); expect(kpis[2]).toContain("$319.79"); expect(kpis[3]).toContain("$138.99");
  expect(host.querySelector("[data-testid=needs-you]")!.textContent).toContain("1 item needs you");
  expect(host.querySelector("[data-testid=queue-count]")!.textContent).toBe("1");
  expect(host.querySelector("[data-testid=aging]")!.textContent).toContain("Atlantic Reefer Co.");
  expect(host.querySelector("[data-testid=trials]")!.textContent).toContain("Northline Freight");
  expect(host.querySelector("[data-testid=renewals]")!.textContent).toContain("$112.50 · Interac e-Transfer");
  const heads = [...host.querySelectorAll("[data-testid=companies] th")].map((h) => h.textContent);
  expect(heads).toEqual(["Account", "Company", "Package", "Trucks / seats", "Status", "Paid through", "Balance", "Pays by"]);
  const rows = [...host.querySelectorAll("[data-testid=companies] tbody tr")].map((r) => [...r.querySelectorAll("td")].map((c) => c.textContent));
  expect(rows[1][0]).toBe("T00009"); expect(rows[1][1]).toContain("Atlantic Reefer Co.");
  expect(rows[1].slice(2)).toEqual(["Pro", "7 / 5", "Past dueGrace ends Dec 19", "Dec 12, 2026", "$138.99", "Interac e-Transfer"]);
  expect(rows[0][4]).toContain("Non-billable"); expect(rows[2][4]).toContain("Trial");
  const links = [...host.querySelectorAll("[data-testid=companies] tbody a")].map((a) => a.getAttribute("href"));
  expect(links).toEqual(["/platform/billing/accounts/1", "/platform/billing/accounts/9", "/platform/billing/accounts/12"]);
  await act(async () => { [...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Past due"))!.click(); });
  expect(host.querySelectorAll("[data-testid=companies] tbody tr")).toHaveLength(1);
  await act(async () => { [...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Finance queue"))!.click(); });
  expect(host.querySelector("[data-testid=queue]")!.textContent).toContain("3 days late");
});

it("Record payment: oldest invoices first, preview, nothing posts until the money is confirmed, request carries cents and a key", async () => {
  const calls: { path: string; body?: Record<string, unknown> }[] = [];
  const mod = await import("../lib/platformAdminFetch");
  const orig = (mod.platformAdminJson as unknown as { getMockImplementation: () => (p: string, i?: RequestInit) => Promise<unknown> }).getMockImplementation();
  (mod.platformAdminJson as unknown as { mockImplementation: (f: unknown) => void }).mockImplementation(async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") { calls.push({ path, body: JSON.parse(String(init.body)) }); return { allocated_cents: 13899, credit_cents: 0, receipt_email: "sent" }; }
    if (path === "/platform/billing/tenants/9/account") {
      const second = { ...ACC.invoices[0], id: 11, invoice_no: "INV-2026-000011", period_start: "2027-01-12", period_end: "2027-02-12", due_on: "2027-01-19" };
      return { ...ACC, balance_due_cents: 27798, invoices: [second, ACC.invoices[0]] };
    }
    return orig(path, init);
  });
  const { default: Page } = await import("./PlatformRecordPaymentPage");
  const host = await mount("/platform/billing/payments/new?tenant=9", <Page />, "/platform/billing/payments/new");
  const q = (l: string) => host.querySelector(`[aria-label="${l}"]`) as HTMLInputElement;
  const post = () => [...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Post payment")) as HTMLButtonElement;
  expect(post().disabled).toBe(true);
  await act(async () => { setValue(q("Amount received"), "150.00"); });
  const rows = [...host.querySelectorAll("[data-testid=allocation] tbody tr")].map((r) => [...r.querySelectorAll("td")].map((c) => c.textContent));
  expect(rows[0][0]).toBe("INV-2026-000010"); expect(rows[0][3]).toBe("$138.99");        // the oldest invoice is paid first, in full
  expect(rows[1][0]).toBe("INV-2026-000011"); expect(rows[1][3]).toBe("$11.01");          // the rest goes to the next one
  expect(host.textContent).toContain("Paid through Jan 12, 2027");
  expect(post().disabled).toBe(true);                                                       // amount alone is not enough: confirm the money arrived
  await act(async () => { q("Confirm money arrived").click(); setValue(q("Reference"), "CA4F9K2M"); });
  expect(post().disabled).toBe(false);
  await act(async () => { post().click(); });
  const body = calls.find((c) => c.path.endsWith("/payments"))!.body!;
  expect(body).toMatchObject({ method: "ETRANSFER", amount_cents: 15000, reference: "CA4F9K2M", email_receipt: true });
  expect(String(body.idempotency_key).length).toBeGreaterThanOrEqual(8);
  expect(host.querySelector("[data-testid=payment-done]")!.textContent).toContain("receipt was emailed");
  (mod.platformAdminJson as unknown as { mockImplementation: (f: unknown) => void }).mockImplementation(orig);
});

it("billing account page: past-due banner, four cards, the action row, invoices, payments, emails and history", async () => {
  const { default: Page } = await import("./PlatformBillingAccountPage");
  const host = await mount("/platform/billing/accounts/9", <Page />, "/platform/billing/accounts/:tenantId");
  expect(host.querySelector("h1")!.textContent).toBe("Account T00009");
  expect(host.textContent).toContain("← Billing");
  const tech = [...host.querySelectorAll("a")].find((a) => a.textContent === "Tenant 9 technical page")!;
  expect(tech.getAttribute("href")).toBe("/platform/tenants/9");
  const banner = host.querySelector("[data-testid=banner]")!.textContent!;
  expect(banner).toContain("Past due"); expect(banner).toContain("Full access continues"); expect(banner).toContain("Dec 19, 2026");
  for (const card of ["Subscription", "Purchased capacity", "Money", "Billing contact"]) expect(host.textContent).toContain(card);
  expect(host.textContent).toContain("Dana Whitfield"); expect(host.textContent).toContain("HST 13% (ON)");
  const actions = [...host.querySelectorAll("[data-testid=actions] a, [data-testid=actions] button")].map((b) => b.textContent);
  expect(actions).toEqual(expect.arrayContaining(["Record payment", "Resend invoice", "Credit note or adjustment", "Change price, package or discount", "Extend trial", "Issue next invoice", "Cancel at period end"]));
  expect([...host.querySelectorAll("[data-testid=actions] a")].find((a) => a.textContent === "Record payment")!.getAttribute("href")).toBe("/platform/billing/payments/new?tenant=9");
  expect(host.querySelector("[data-testid=invoices]")!.textContent).toContain("INV-2026-000010");
  expect(host.querySelector("[data-testid=invoices]")!.textContent).toContain("Overdue");
  expect(host.querySelector("[data-testid=payments]")!.textContent).toContain("CA7D2P5Q1");
  expect(host.querySelector("[data-testid=notices]")!.textContent).toContain("is due soon");
  expect(host.querySelector("[data-testid=history]")!.textContent).toContain("Invoice issued");
});
