import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({ boxes: [] as any[], calls: [] as string[], items: [] as any[], failLogin: true }));

vi.mock("../api", () => ({
  emailDiscover: async (a: string) => ({ provider: "IONOS", host: "smtp.ionos.com", port: 587, security: "starttls", hint: "Login is the full email address.", source: "mx" }),
  emailOverview: async () => ({ mailboxes: fake.boxes.map((b) => ({ ...b })), modules: [{ code: "payroll", label: "Payroll" }], routes: {}, paused: false }),
  emailCreateMailbox: async (a: string, n: string) => { fake.calls.push(`create ${a}`); fake.boxes.push({ id: 1, email_address: a, display_name: n, lifecycle: "draft", is_master: false, ready: false, health: null, candidate_state: null }); return { mailbox_id: 1 }; },
  emailNewConfig: async (id: number, b: any) => { fake.calls.push(`config ${id} ${b.host}:${b.port} ${b.security} user=${b.username} sender=${b.sender_address}`); return fake.failLogin ? { config_id: 5, verified: false, error_class: "auth_failed" } : { config_id: 6, verified: true, error_class: null }; },
  emailActivateConfig: async (id: number) => { fake.calls.push(`activate ${id}`); Object.assign(fake.boxes[0], { ready: true, lifecycle: "active", is_master: true }); return { active: true }; },
  emailSetRoute: async () => ({ ok: true }),
  emailTestEmail: async (id: number, to: string) => { fake.calls.push(`test ${id} ${to}`); return { request_id: 9 }; },
  emailActionRequired: async () => ({ counts: { total: fake.items.length }, items: fake.items, reported_not_received: [] }),
  emailHistory: async () => ({ business_event_key: "k", requests: [] }),
  emailResend: async (id: number, reason: string, scope: string) => { fake.calls.push(`resend ${id} ${scope}`); fake.items = []; return { request_id: 10 }; },
}));

import CompanyEmailSettingsPage from "./CompanyEmailSettingsPage";

let root: Root; let host: HTMLDivElement;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
beforeEach(() => { fake.boxes = []; fake.calls = []; fake.items = []; fake.failLogin = true; host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); });

const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const click = async (el: Element | null) => { await act(async () => { (el as HTMLElement).click(); }); await flush(); };
function type(id: string, value: string) {
  const el = host.querySelector<HTMLInputElement>(`#${id}`)!;
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  act(() => { setter.call(el, value); el.dispatchEvent(new Event("input", { bubbles: true })); });
}
const button = (label: string) => [...host.querySelectorAll("button")].find((b) => b.textContent?.includes(label)) ?? null;

describe("Company Email settings", () => {
  it("adds a mailbox through the normal form, shows a failed login, then connects and shows ready", async () => {
    await act(async () => { root.render(<CompanyEmailSettingsPage />); }); await flush();
    await click(button("Add mailbox"));
    type("ce-address", "payroll@zayanlogistics.com");
    await act(async () => { host.querySelector<HTMLInputElement>("#ce-address")!.dispatchEvent(new FocusEvent("focusout", { bubbles: true })); }); await flush();
    expect(host.querySelector("[data-testid=discovery]")?.textContent).toContain("IONOS");
    type("ce-password", "wrong");
    await click(button("Test and connect"));
    expect(host.querySelector("[role=alert]")?.textContent).toContain("refused the login");
    expect(fake.calls.some((c) => c.startsWith("activate"))).toBe(false);
    fake.failLogin = false; type("ce-password", "right");
    await click(button("Test and connect"));
    expect(fake.calls).toContain("config 1 smtp.ionos.com:587 starttls user=payroll@zayanlogistics.com sender=payroll@zayanlogistics.com");
    expect(fake.calls).toContain("activate 6");
    expect(host.textContent).toContain("Ready to send");
    expect(host.querySelector<HTMLInputElement>("#ce-password")!.value).toBe(""); // the password is cleared after connecting
  });

  it("the shared Action Required list shows a partial failure and resends only to the failed recipients", async () => {
    fake.items = [{ id: 7, business_event_key: "k", module: "payroll", source_type: "settlement", source_id: "1", template_key: "settlement_statement", state: "partial", state_reason: null,
      required_outstanding: 1, resend_seq: 0, attempt_count: 1, created_at: "2026-12-13T10:00:00Z", finished_at: null, next_attempt_at: null, sender_address: "payroll@zayanlogistics.com",
      recipients: [{ kind: "to", address: "a@x.org", outcome: "accepted", required: true, code: "250" }, { kind: "cc", address: "b@x.org", outcome: "rejected", required: true, code: "550" }], last_error: null }];
    await act(async () => { root.render(<CompanyEmailSettingsPage />); }); await flush();
    expect(host.textContent).toContain("Some recipients failed");
    expect(host.textContent).toContain("b@x.org — refused");
    await click(button("Resend to those who did not receive it"));
    expect(fake.calls).toContain("resend 7 failed_only");
    expect(host.textContent).toContain("Nothing needs attention");
  });
});
