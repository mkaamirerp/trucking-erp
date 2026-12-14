import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({ check: "none" as "none" | "returning", checks: [] as string[], recovered: [] as string[], companies: null as any, reactivated: [] as number[], submitted: 0 }));
vi.mock("../api", () => ({
  checkWorkspaceIntakeEmail: async (e: string) => { fake.checks.push(e); return { outcome: fake.check, normalized_email: e }; },
  requestWorkspaceRecovery: async (e: string) => { fake.recovered.push(e); return { ok: true, message: "sent" }; },
  submitWorkspaceIntake: async () => { fake.submitted++; },
  loadRecoveredCompanies: async () => { if (!fake.companies) throw new Error(JSON.stringify({ detail: "Invalid or expired link. Request a new verification link." })); return fake.companies; },
  requestCompanyReactivation: async (_t: string, id: number) => { fake.reactivated.push(id); return { ok: true, message: "Your request was sent to TruckERP support. Nothing was changed yet; support will contact you." }; },
}));

import WorkspaceIntakePage from "./WorkspaceIntakePage";
import ReturningOwnerPage from "./ReturningOwnerPage";

let root: Root; let host: HTMLDivElement;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
beforeEach(() => { fake.check = "none"; fake.checks = []; fake.recovered = []; fake.companies = null; fake.reactivated = []; fake.submitted = 0; host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); });
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const render = async (ui: React.ReactElement, url = "/") => { await act(async () => { root.render(<MemoryRouter initialEntries={[url]}>{ui}</MemoryRouter>); }); await flush(); };
const setValue = async (el: HTMLInputElement, v: string) => { await act(async () => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(el, v); el.dispatchEvent(new Event("input", { bubbles: true })); }); };
const blur = async (el: HTMLElement) => { await act(async () => { el.dispatchEvent(new FocusEvent("focusout", { bubbles: true })); el.dispatchEvent(new FocusEvent("blur")); }); await flush(); };
const click = async (el: Element | null) => { expect(el).not.toBeNull(); await act(async () => { (el as HTMLElement).click(); }); await flush(); };
const emailInput = () => host.querySelector<HTMLInputElement>('input[autocomplete="email"]')!;
const withPackage = "/workspace-intake?package=FREE_TRIAL";

describe("Signup first page: email checked before any button", () => {
  it("checks the email when the field is left, and a new email shows nothing extra", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "new.owner@example.com"); await blur(emailInput());
    expect(fake.checks).toEqual(["new.owner@example.com"]);
    expect(host.querySelector("[data-testid=returning-owner-notice]")).toBeNull();
    expect(fake.submitted).toBe(0);
  });
  it("does not call the server for something that is not an email address", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "not-an-email"); await blur(emailInput());
    expect(fake.checks).toEqual([]);
  });
  it("a returning email shows Welcome back with a working verification button, and never any company or status", async () => {
    fake.check = "returning";
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "Owner@Example.com"); await blur(emailInput());
    const notice = host.querySelector("[data-testid=returning-owner-notice]")!;
    expect(notice.textContent).toContain("Welcome back to TruckERP");
    expect(notice.textContent).toContain("Verify your email");
    expect(notice.textContent!.toLowerCase()).not.toMatch(/suspended|closed|trial|payment|balance/);
    const btn = [...notice.querySelectorAll("button")].find((b) => b.textContent === "Email me a verification link")!;
    expect((btn as HTMLButtonElement).disabled).toBe(false);          // the action the old screen told people to take but blocked
    await click(btn);
    expect(fake.recovered).toEqual(["owner@example.com"]);
    expect(host.querySelector("[data-testid=recovery-sent]")!.textContent).toContain("we sent a verification link");
  });
});

const company = (o: Record<string, unknown>) => ({ tenant_id: 1, company: "Zayan Logistics", workspace: "zayan.truckerp.me", plan: "PRO", account_status: "Active", subscription_status: "Active", action: "sign_in", action_label: "Sign in", message: "Your company is active.", login_url: "https://zayan.truckerp.me/login", ...o });

describe("Returning owner page (opened from the emailed link)", () => {
  it("an invalid or expired link shows an error and no company data", async () => {
    await render(<ReturningOwnerPage />, "/returning-owner?token=bad");
    expect(host.textContent).toContain("Invalid or expired link");
    expect(host.querySelector("[data-testid=welcome-back]")).toBeNull();
  });
  it("shows each company independently with account and subscription status and its own action", async () => {
    fake.companies = { first_name: "Mohammad", email: "o@example.com", support_email: "support@truckerp.me", support_phone: null, companies: [
      company({}),
      company({ tenant_id: 2, company: "XYZ Freight", account_status: "Suspended", action: "contact_support", action_label: "Contact support", login_url: null, message: "This company is suspended." }),
      company({ tenant_id: 3, company: "Old Haulage", account_status: "Closed", subscription_status: "Cancelled", action: "request_reactivation", action_label: "Request reactivation", login_url: null, message: "closed" }),
    ] };
    await render(<ReturningOwnerPage />, "/returning-owner?token=good-token-value");
    expect(host.querySelector("[data-testid=welcome-back]")!.textContent).toBe("Welcome back, Mohammad");
    expect(host.querySelector("[data-testid=company-1] a")!.getAttribute("href")).toBe("https://zayan.truckerp.me/login");
    const s = host.querySelector("[data-testid=company-2]")!.textContent!;
    expect(s).toContain("Suspended"); expect(s).toContain("Subscription"); expect(s).toContain("Active");        // paid but suspended: shown separately
    expect([...host.querySelectorAll("[data-testid=company-2] a, [data-testid=company-2] button")].some((e) => /pay|reactivate/i.test(e.textContent ?? ""))).toBe(false);
    await click([...host.querySelectorAll("[data-testid=company-3] button")].find((b) => b.textContent === "Request reactivation")!);
    expect(fake.reactivated).toEqual([3]);
    expect(host.querySelector("[data-testid=company-3]")!.textContent).toContain("Nothing was changed yet");
  });
});
