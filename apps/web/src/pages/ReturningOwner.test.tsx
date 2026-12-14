import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({ hints: [] as any[], check: "none" as "none" | "returning", checks: [] as string[], recovered: [] as string[], companies: null as any, reactivated: [] as number[], submitted: 0, gate: null as Promise<void> | null }));
vi.mock("../api", () => ({
  checkWorkspaceIntakeEmail: async (e: string) => { fake.checks.push(e); if (fake.gate) await fake.gate; return { outcome: fake.check, normalized_email: e, companies: fake.check === "returning" ? fake.hints : [] }; },
  requestWorkspaceRecovery: async (e: string) => { fake.recovered.push(e); return { ok: true, message: "sent" }; },
  submitWorkspaceIntake: async () => { fake.submitted++; },
  loadRecoveredCompanies: async () => { if (!fake.companies) throw new Error(JSON.stringify({ detail: "Invalid or expired link. Request a new verification link." })); return fake.companies; },
  requestCompanyReactivation: async (_t: string, id: number) => { fake.reactivated.push(id); return { ok: true, message: "Your request was sent to TruckERP support. Nothing was changed yet; support will contact you." }; },
}));

import WorkspaceIntakePage from "./WorkspaceIntakePage";
import ReturningOwnerPage from "./ReturningOwnerPage";

let root: Root; let host: HTMLDivElement;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
beforeEach(() => { fake.check = "none"; fake.hints = []; fake.checks = []; fake.recovered = []; fake.companies = null; fake.reactivated = []; fake.submitted = 0; fake.gate = null; host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); });
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const render = async (ui: React.ReactElement, url = "/") => { await act(async () => { root.render(<MemoryRouter initialEntries={[url]}>{ui}</MemoryRouter>); }); await flush(); };
const setValue = async (el: HTMLInputElement, v: string) => { await act(async () => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(el, v); el.dispatchEvent(new Event("input", { bubbles: true })); }); };
const blur = async (el: HTMLElement) => { await act(async () => { el.dispatchEvent(new FocusEvent("focusout", { bubbles: true })); el.dispatchEvent(new FocusEvent("blur")); }); await flush(); };
const click = async (el: Element | null) => { expect(el).not.toBeNull(); await act(async () => { (el as HTMLElement).click(); }); await flush(); };
const emailInput = () => host.querySelector<HTMLInputElement>('input[autocomplete="email"]')!;
const withPackage = "/workspace-intake?package=FREE_TRIAL";

const wait = (ms: number) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });
const submitBtn = () => host.querySelector<HTMLButtonElement>('button[type="submit"]')!;

describe("Signup first page: email checked before any button", () => {
  it("checks a valid email 500 ms after typing stops (not before), once", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "new.owner@example.com");
    await wait(200); expect(fake.checks).toEqual([]);
    await wait(400); expect(fake.checks).toEqual(["new.owner@example.com"]);
    expect(host.querySelector("[data-testid=returning-owner-notice]")).toBeNull();
    await wait(700); expect(fake.checks.length).toBe(1);
  });
  it("typing again restarts the 500 ms wait", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "a@example.com"); await wait(300);
    await setValue(emailInput(), "ab@example.com"); await wait(300);
    expect(fake.checks).toEqual([]);
    await wait(300); expect(fake.checks).toEqual(["ab@example.com"]);
  });
  it("field exit checks immediately, and the timer then does not repeat it", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "exit@example.com"); await blur(emailInput());
    expect(fake.checks).toEqual(["exit@example.com"]);
    await wait(700); expect(fake.checks.length).toBe(1);
  });
  it("supports autofill: a value set in the box without typing is read on field exit", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    emailInput().value = "autofill@example.com";                       // browser fills the DOM value, React state not yet updated
    await blur(emailInput());
    expect(fake.checks).toEqual(["autofill@example.com"]);
  });
  it("does not ask for something that is not an email address, and never twice for the same address", async () => {
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "not-an-email"); await blur(emailInput()); await wait(600);
    expect(fake.checks).toEqual([]);
    await setValue(emailInput(), "dup@example.com"); await blur(emailInput()); await blur(emailInput()); await wait(600);
    await setValue(emailInput(), "Dup@Example.com "); await blur(emailInput()); await wait(600);
    expect(fake.checks).toEqual(["dup@example.com"]);
  });
  it("ignores a stale answer when the email changed while the check was running", async () => {
    let release!: () => void;
    fake.gate = new Promise<void>((r) => { release = r; });
    fake.check = "returning";
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "first@example.com"); await blur(emailInput());       // request 1 stays open
    fake.gate = null; fake.check = "none";
    await setValue(emailInput(), "second@example.com"); await blur(emailInput());      // request 2 answers at once: none
    await act(async () => { release(); }); await flush();
    expect(fake.checks).toEqual(["first@example.com", "second@example.com"]);
    expect(host.querySelector("[data-testid=returning-owner-notice]")).toBeNull();      // the old 'returning' answer did not leak onto the new address
  });
  it("disables Submit while the check is pending or running, and enables it after a clean answer", async () => {
    let release!: () => void;
    fake.gate = new Promise<void>((r) => { release = r; });
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "wait@example.com");
    expect(submitBtn().disabled).toBe(true); expect(submitBtn().textContent).toContain("Checking email");   // pending (timer not fired yet)
    await blur(emailInput());
    expect(submitBtn().disabled).toBe(true);                                                              // request running
    await act(async () => { release(); }); await flush();
    expect(submitBtn().disabled).toBe(false);
  });
  it("a returning email shows Welcome back, then each company with its general status and a Sign in button; verification stays optional", async () => {
    fake.check = "returning";
    fake.hints = [
      { company: "Zayan Logistics", general_status: "Active", sign_in_url: "https://zayan.truckerp.me/login", note: null },
      { company: "XYZ Freight", general_status: "Suspended", sign_in_url: "https://xyz.truckerp.me/login", note: null },
      { company: "Half Built Inc", general_status: "Setup not finished", sign_in_url: null, note: "Contact TruckERP support and we will finish it for you." },
    ];
    await render(<WorkspaceIntakePage />, withPackage);
    await setValue(emailInput(), "Owner@Example.com"); await blur(emailInput());
    const notice = host.querySelector("[data-testid=returning-owner-notice]")!;
    expect(notice.textContent).toContain("Welcome back to TruckERP");
    const rows = [...notice.querySelectorAll("[data-testid=returning-company]")];
    expect(rows.map((r) => r.querySelector("p")!.textContent)).toEqual(["Zayan Logistics", "XYZ Freight", "Half Built Inc"]);
    expect(rows.map((r) => r.querySelector("[data-testid=returning-company-status]")!.textContent)).toEqual(["Status: Active", "Status: Suspended", "Status: Setup not finished"]);
    const links = [...notice.querySelectorAll("a[data-testid=returning-sign-in]")] as HTMLAnchorElement[];
    expect(links.map((a) => a.getAttribute("href"))).toEqual([
      "https://zayan.truckerp.me/login?email=owner%40example.com", "https://xyz.truckerp.me/login?email=owner%40example.com"]);   // direct to the workspace login, one per company
    expect(rows[2].querySelector("a")).toBeNull();                                                                       // no sign-in where nobody can sign in; support guidance instead
    expect(rows[2].textContent).toContain("Contact TruckERP support");
    expect(notice.textContent!.toLowerCase()).not.toMatch(/balance|invoice|payment|owing|\$/);
    const btn = [...notice.querySelectorAll("button")].find((b) => b.textContent === "Email me a verification link (optional)")!;
    expect((btn as HTMLButtonElement).disabled).toBe(false);
    await click(btn);
    expect(fake.recovered).toEqual(["owner@example.com"]);
    expect(host.querySelector("[data-testid=recovery-sent]")!.textContent).toContain("we sent a verification link");
    expect(submitBtn().disabled).toBe(true);                                                              // a second company is not started from here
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
