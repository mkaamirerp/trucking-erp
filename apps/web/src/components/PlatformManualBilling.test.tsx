// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const SUB = { exists: true, status: "TRIAL_ACTIVE", package_code: "BASIC", trial_started_at: null, trial_ends_at: "2027-01-10T12:00:00+00:00", trial_days_left: 12,
  trial_expired: false, catalogue_version_id: null, internal_grant: null, billing_state: "trial", access_through: null };
const TERMS = { id: 1, package_code: "BASIC", billing_interval: "MONTHLY", base_cents: 12500, price_source: "CUSTOM", units: 3, seats: 2, discount_bps: 1000, discount_cents: 0,
  tax_rate_bps: 0, note: null, reason: "agreed", created_by: "o", created_at: "2026-12-15", discount_total_cents: 1250, net_cents: 11250, tax_cents: 0, total_cents: 11250 };
const INV = { id: 7, invoice_no: "INV-2026-000001", period_start: "2026-12-15", period_end: "2027-01-15", lines: [], subtotal_cents: 12500, discount_cents: 1250, tax_cents: 0,
  total_cents: 11250, paid_cents: 5000, due_cents: 6250, currency: "CAD", status: "ISSUED", issued_at: "2026-12-15T00:00:00Z", due_on: "2026-12-22", issued_by: "o", voided_at: null, voided_by: null, void_reason: null };
let account: Record<string, unknown>;
const calls: { path: string; body?: unknown }[] = [];
vi.mock("../lib/platformAdminFetch", () => ({
  PlatformAdminUnauthorizedError: class extends Error {},
  platformAdminJson: vi.fn(async (path: string, init?: RequestInit) => {
    calls.push({ path, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (path.endsWith("/account")) return account;
    if (path.endsWith("/quote")) return { base_cents: 12500, discount_cents: 1250, net_cents: 11250, tax_cents: 0, total_cents: 11250, price_source: "CUSTOM" };
    if (path.endsWith("/payments")) return { allocated_cents: 6250, credit_cents: 750 };
    return {};
  }),
}));
vi.mock("./PlatformShellLayout", () => ({ signalPlatformAdminUnauthorized: vi.fn() }));

let root: Root | null = null;
afterEach(() => { act(() => root?.unmount()); root = null; document.body.innerHTML = ""; calls.length = 0; });
const setValue = (el: HTMLInputElement | HTMLSelectElement, v: string) => {
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, v);
  el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
};
async function mount() {
  const { default: Panel } = await import("./PlatformManualBillingPanel");
  const host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host);
  await act(async () => { root!.render(<MemoryRouter><Panel tenantId={12} /></MemoryRouter>); });
  return host;
}
const button = (host: HTMLElement, label: string) => [...host.querySelectorAll("button")].find((b) => b.textContent === label) as HTMLButtonElement | undefined;
const q = (host: HTMLElement, label: string) => host.querySelector(`[aria-label="${label}"]`) as HTMLInputElement;

it("a trial company with no price: only 'Set price' works, Activate is disabled until terms exist", async () => {
  account = { tenant_id: 12, account_no: "T00012", terms: null, terms_history: [], invoices: [], payments: [], balance_due_cents: 0, credit_cents: 0, grace_days: 7, subscription: SUB };
  const host = await mount();
  expect(host.textContent).toContain("No agreed price yet");
  expect(button(host, "Activate subscription")!.disabled).toBe(true);
  expect(button(host, "Extend trial")).toBeTruthy();
  expect(button(host, "Issue next invoice")).toBeUndefined();            // not billed yet
});

it("set terms: shows the calculated price, saves cents with the reason, and the reason is required", async () => {
  account = { tenant_id: 12, account_no: "T00012", terms: null, terms_history: [], invoices: [], payments: [], balance_due_cents: 0, credit_cents: 0, grace_days: 7, subscription: SUB };
  const host = await mount();
  await act(async () => { button(host, "Set price and package")!.click(); });
  expect(button(host, "Save agreement")!.disabled).toBe(true);           // no reason yet
  await act(async () => { setValue(q(host, "Custom price"), "125"); setValue(q(host, "Discount percent"), "10"); setValue(q(host, "Terms reason"), "Agreed by phone"); });
  await act(async () => { button(host, "Show price")!.click(); });
  expect(host.querySelector("[data-testid=quote]")!.textContent).toContain("$112.50");
  await act(async () => { button(host, "Save agreement")!.click(); });
  const saved = calls.find((c) => c.path.endsWith("/terms"))!.body as Record<string, unknown>;
  expect(saved).toMatchObject({ custom_price_cents: 12500, discount_percent: 10, billing_interval: "MONTHLY", reason: "Agreed by phone" });
});

it("an active company: invoices and payments listed, record payment sends cents, a request key and the date", async () => {
  account = { tenant_id: 12, account_no: "T00012", terms: TERMS, terms_history: [TERMS], invoices: [INV], balance_due_cents: 6250, credit_cents: 0, grace_days: 7,
    payments: [{ id: 3, kind: "PAYMENT", method: "ETRANSFER", amount_cents: 5000, received_on: "2026-12-16", payer: "Crossbay", reference: "CA4F9K2M", note: null, recorded_by: "o",
      created_at: "2026-12-16", reverses_payment_id: null, reverse_reason: null, reversed_by_id: null }],
    subscription: { ...SUB, status: "ACTIVE", billing_state: "paid", access_through: "2026-12-22" } };
  const host = await mount();
  expect(host.querySelector("[data-testid=terms-summary]")!.textContent).toContain("$112.50 per month");
  expect(host.textContent).toContain("INV-2026-000001"); expect(host.textContent).toContain("$62.50 by 2026-12-22"); expect(host.textContent).toContain("CA4F9K2M");
  expect(button(host, "Activate subscription")).toBeUndefined();          // already paying
  await act(async () => { button(host, "Record payment")!.click(); });
  await act(async () => { setValue(q(host, "Amount received"), "62.50"); setValue(q(host, "Reference"), "ZZ99"); });
  await act(async () => { host.querySelector<HTMLButtonElement>("[data-testid=payment-form] button")!.click(); });
  const body = calls.find((c) => c.path.endsWith("/payments"))!.body as Record<string, unknown>;
  expect(body).toMatchObject({ method: "ETRANSFER", amount_cents: 6250, reference: "ZZ99" });
  expect(String(body.idempotency_key).length).toBeGreaterThanOrEqual(8);
  expect(host.textContent).toContain("Payment recorded: $62.50 applied to invoices, $7.50 credit left.");
});
