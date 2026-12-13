import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({ boxes: [] as any[], calls: [] as string[], items: [] as any[], failLogin: true, conflict: false, nextId: 1 }));
const MODULES = [{ code: "hr", label: "Human Resources" }, { code: "payroll", label: "Payroll" }, { code: "dispatch", label: "Dispatch" }];
const mk = (a: string) => ({ id: fake.nextId++, email_address: a, display_name: a, lifecycle: "draft", is_master: false, ready: false, health: null, last_error_class: null, host: null, port: null, security: null, username: null, departments: [], legacy_assignments: [], candidate_state: null });

vi.mock("../api", () => ({
  emailDiscover: async () => ({ provider: "IONOS", host: "smtp.ionos.com", port: 587, security: "starttls", hint: "Login is the full email address.", source: "mx" }),
  emailOverview: async () => ({ mailboxes: fake.boxes.map((b) => ({ ...b })), modules: MODULES, routes: {}, effective: MODULES.map((m) => ({ module: m.code, label: m.label, mailbox: fake.boxes.find((b) => b.is_master)?.email_address ?? null, override: false, state: "active" })), paused: false }),
  emailCreateMailbox: async (a: string) => { fake.calls.push(`create ${a}`); const b = mk(a); fake.boxes.push(b); return { mailbox_id: b.id }; },
  emailNewConfig: async (id: number, b: any) => { fake.calls.push(`config ${id} ${b.host}:${b.port} ${b.security} user=${b.username} sender=${b.sender_address} send_to=${b.send_to}`); return fake.failLogin ? { config_id: 5, verified: false, error_class: "auth_failed" } : { config_id: 6, verified: true, error_class: null }; },
  emailActivateConfig: async (id: number, body: any) => {
    fake.calls.push(`activate ${id} ${body.role} [${body.departments}] replace=${body.replace}`);
    if (fake.conflict && !body.replace) throw new Error(JSON.stringify({ detail: { message: "x", conflicts: [{ module: "payroll", current: "old@x.org" }] } }));
    const b = fake.boxes[fake.boxes.length - 1]; Object.assign(b, { ready: true, lifecycle: "active", is_master: body.role === "master", departments: body.departments }); return { active: true };
  },
  emailRetest: async (id: number) => { fake.calls.push(`retest ${id}`); return { ok: true, error_class: null }; },
  emailDisable: async (id: number) => { fake.calls.push(`disable ${id}`); fake.boxes.find((b) => b.id === id).lifecycle = "suspended"; return { ok: true }; },
  emailEnable: async () => ({ ok: true }),
  emailRemove: async (id: number, c: boolean) => { fake.calls.push(`remove ${id} confirm=${c}`); if (!c) throw new Error(JSON.stringify({ detail: { message: "m", departments: ["payroll"] } })); fake.boxes = fake.boxes.filter((b) => b.id !== id); return { removed: true, departments_returned_to_main: ["payroll"] }; },
  emailChangeDepartments: async () => ({ ok: true }),
  emailActionRequired: async () => ({ counts: { total: fake.items.length }, items: fake.items, reported_not_received: [] }),
  emailHistory: async () => ({ business_event_key: "k", requests: [] }),
  emailResend: async (id: number, _r: string, scope: string) => { fake.calls.push(`resend ${id} ${scope}`); fake.items = []; return { request_id: 10 }; },
}));

import CompanyEmailSettingsPage from "./CompanyEmailSettingsPage";

let root: Root; let host: HTMLDivElement;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
beforeEach(() => { fake.boxes = []; fake.calls = []; fake.items = []; fake.failLogin = true; fake.conflict = false; fake.nextId = 1; host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); });

const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const click = async (el: Element | null) => { expect(el).not.toBeNull(); await act(async () => { (el as HTMLElement).click(); }); await flush(); };
function type(sel: string, value: string) {
  const el = host.querySelector<HTMLInputElement>(sel)!;
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  act(() => { setter.call(el, value); el.dispatchEvent(new Event("input", { bubbles: true })); });
}
const button = (label: string) => [...host.querySelectorAll("button")].find((b) => b.textContent?.includes(label)) ?? null;
const render = async () => { await act(async () => { root.render(<CompanyEmailSettingsPage />); }); await flush(); };

describe("Company Email Settings (owner-approved layout)", () => {
  it("starts with no connected accounts: master form on top, the three departmental examples, Add Departmental disabled", async () => {
    await render();
    const text = host.textContent ?? "";
    expect(text.indexOf("Master Company Email")).toBeLessThan(text.indexOf("Departmental Emails"));
    expect(text).toContain("One email account is all you need to get started.");
    expect([...host.querySelectorAll("[data-testid=dept-examples] li strong")].map((e) => e.textContent)).toEqual(["Human Resources", "Payroll", "Dispatch"]);
    expect(text).toContain("Departments without a dedicated email account will automatically use your master company email.");
    expect((button("Add Departmental Email") as HTMLButtonElement).disabled).toBe(true);
    expect(button("Save & Activate")).toBeNull();
  });

  it("master: a failed test shows the real reason and offers no Save & Activate; a passed test does, and activation makes it master", async () => {
    await render();
    type("#ce-address-master", "info@zayanlogistics.com");
    await act(async () => { host.querySelector<HTMLInputElement>("#ce-address-master")!.dispatchEvent(new FocusEvent("focusout", { bubbles: true })); }); await flush();
    expect(host.querySelector("[data-testid=discovery]")?.textContent).toContain("IONOS");
    type("#ce-password-master", "wrong");
    await click(button("Test Connection"));
    expect(host.querySelector("[role=alert]")?.textContent).toContain("refused the login");
    expect(button("Save & Activate")).toBeNull();
    fake.failLogin = false; type("#ce-password-master", "right");
    await click(button("Test Connection"));
    expect(fake.calls).toContain("config 1 smtp.ionos.com:587 starttls user=info@zayanlogistics.com sender=info@zayanlogistics.com send_to=info@zayanlogistics.com");
    expect(host.querySelector("[role=status]")?.textContent).toContain("test message was sent");
    expect(fake.calls.some((c) => c.startsWith("activate"))).toBe(false);
    await click(button("Save & Activate"));
    expect(fake.calls).toContain("activate 6 master [] replace=false");
    expect(host.textContent).toContain("Master");
    expect(host.textContent).toContain("Connected");
    expect(host.querySelector("[data-testid=dept-examples]")).not.toBeNull();   // still no departmental account: examples stay
    expect((button("Add Departmental Email") as HTMLButtonElement).disabled).toBe(false);
  });

  it("departmental: choose departments, confirm replacing an existing assignment, then manage the account", async () => {
    fake.boxes = [{ ...mk("info@zayanlogistics.com"), lifecycle: "active", is_master: true, ready: true, health: "ok", departments: [] }];
    fake.failLogin = false; fake.conflict = true;
    await render();
    await click(button("Add Departmental Email"));
    type("#ce-address-department", "payroll@zayanlogistics.com"); type("#ce-password-department", "pw");
    expect((button("Test Connection") as HTMLButtonElement).disabled).toBe(true);           // needs a department
    await click([...host.querySelectorAll("label")].find((l) => l.textContent === "Payroll")!.querySelector("input"));
    await click(button("Test Connection"));
    await click(button("Save & Activate"));
    expect(host.textContent).toContain("Payroll currently sends from old@x.org");
    await click(button("Replace and activate"));
    expect(fake.calls).toContain("activate 6 department [payroll] replace=true");
    expect(host.textContent).toContain("Sends for: Payroll");
    expect(host.querySelector("[data-testid=dept-examples]")).toBeNull();                   // actual accounts replace the examples
    for (const l of ["Edit", "Retest", "Change Department", "Disable", "Remove"]) expect(button(l)).not.toBeNull();
    await click([...host.querySelectorAll("[data-testid=mailbox-2] button")].find((b) => b.textContent === "Retest") ?? null); expect(fake.calls).toContain("retest 2");
    await click([...host.querySelectorAll("[data-testid=mailbox-2] button")].find((b) => b.textContent === "Disable") ?? null); expect(host.textContent).toContain("will not send until it is enabled again");
    await click([...host.querySelectorAll("[data-testid=mailbox-2] button")].find((b) => b.textContent === "Remove") ?? null);
    expect(host.textContent).toContain("Payroll will return to the master company email");
    await click(button("Remove account")); expect(fake.calls).toContain("remove 2 confirm=true");
  });

  it("the shared Action Required list shows a partial failure and resends only to the failed recipients", async () => {
    fake.items = [{ id: 7, business_event_key: "k", module: "payroll", source_type: "settlement", source_id: "1", template_key: "settlement_statement", state: "partial", state_reason: null,
      required_outstanding: 1, resend_seq: 0, attempt_count: 1, created_at: "2026-12-13T10:00:00Z", finished_at: null, next_attempt_at: null, sender_address: "payroll@zayanlogistics.com",
      recipients: [{ kind: "to", address: "a@x.org", outcome: "accepted", required: true, code: "250" }, { kind: "cc", address: "b@x.org", outcome: "rejected", required: true, code: "550" }], last_error: null }];
    await render();
    expect(host.textContent).toContain("b@x.org — refused");
    await click(button("Resend to those who did not receive it"));
    expect(fake.calls).toContain("resend 7 failed_only");
    expect(host.textContent).toContain("Nothing needs attention");
  });
});
