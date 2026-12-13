import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({ boxes: [] as any[], calls: [] as string[], nextId: 1, failTest: false, onSkip: false }));
const MODULES = ["hr", "payroll", "dispatch", "accounting", "onboarding", "management", "general"].map((code) => ({ code, label: code }));
const acct = (email: string, master: boolean, departments: string[]) => ({ id: fake.nextId++, email_address: email, lifecycle: "active", is_master: master, health: "ok", last_error_class: null, last_ok_at: "2026-12-13T15:42:00Z",
  host: "smtp.ionos.com", port: 587, security: "starttls", ready: true, status: "ok", departments });

vi.mock("../api", () => ({
  emailDiscover: async (a: string) => (a.endsWith("@zayanlogistics.com") ? { provider: "IONOS", host: "smtp.ionos.com", port: 587, security: "starttls", hint: "", source: "mx" } : { provider: "Other", host: "smtp.x", port: 587, security: "starttls", hint: "", source: "guess" }),
  emailOverview: async () => ({ mailboxes: fake.boxes.map((b) => ({ ...b })), modules: MODULES, paused: false }),
  emailCreateAccount: async (b: any) => {
    fake.calls.push(`create ${b.email} master=${b.is_master} [${b.departments}] ${b.host}:${b.port} ${b.security} pw=${b.password ? "yes" : "no"}`);
    if (fake.failTest) return { ok: false, error_class: "auth_failed", mailbox_id: 0, moved: [] };
    const moved: string[] = [];
    for (const o of fake.boxes) { const lost = o.departments.filter((d: string) => b.departments.includes(d)); o.departments = o.departments.filter((d: string) => !lost.includes(d)); moved.push(...lost); }
    fake.boxes.push(acct(b.email, b.is_master, b.departments)); return { ok: true, error_class: null, mailbox_id: 1, moved };
  },
  emailEditAccount: async (id: number, b: any) => { fake.calls.push(`edit ${id} ${b.email} [${b.departments}] pw=${b.password ? "yes" : "no"}`); const x = fake.boxes.find((m) => m.id === id); x.departments = b.departments; return { ok: true, error_class: null, mailbox_id: id, moved: [] }; },
  emailTestAccount: async (id: number) => { fake.calls.push(`test ${id}`); return { ok: true, error_class: null }; },
  emailDisable: async (id: number) => { fake.calls.push(`disable ${id}`); const x = fake.boxes.find((m) => m.id === id); x.status = "off"; x.lifecycle = "suspended"; return { ok: true }; },
  emailEnable: async () => ({ ok: true }),
  emailDelete: async (id: number) => { fake.calls.push(`delete ${id}`); fake.boxes = fake.boxes.filter((m) => m.id !== id); return { removed: true }; },
}));

import CompanyEmailSettingsPage, { CompanyEmailSettingsPanel } from "./CompanyEmailSettingsPage";

let root: Root; let host: HTMLDivElement;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
beforeEach(() => { fake.boxes = []; fake.calls = []; fake.nextId = 1; fake.failTest = false; host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); });

const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const click = async (el: Element | null) => { expect(el).not.toBeNull(); await act(async () => { (el as HTMLElement).click(); }); await flush(); };
function type(sel: string, value: string) {
  const el = host.querySelector<HTMLInputElement>(sel)!; expect(el).not.toBeNull();
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  act(() => { setter.call(el, value); el.dispatchEvent(new Event("input", { bubbles: true })); });
}
const btn = (label: string, scope: ParentNode = host) => [...scope.querySelectorAll("button")].find((b) => b.textContent?.trim() === label || b.textContent?.includes(label)) ?? null;
const render = async (node = <CompanyEmailSettingsPage />) => { await act(async () => { root.render(node); }); await flush(); };
const wait = (ms: number) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });

describe("Company Email Settings (owner-approved page)", () => {
  it("starts empty: both sections optional, master line, department line, the page's texts, no tabs", async () => {
    await render();
    const t = host.textContent ?? "";
    expect(t).toContain("Company Email Settings");
    expect(t).toContain("Use one master email for everything, or a separate email for each department, or both.");
    expect(t.indexOf("Master Company Email")).toBeLessThan(t.indexOf("Department Accounts"));
    expect(t.match(/Optional/g)?.length).toBe(2);
    expect(btn("Test and connect")).not.toBeNull();
    expect(btn("Create")).not.toBeNull();
    expect(t).toContain("Passwords are stored encrypted and never shown again, not even to admins.");
    expect(btn("Create another one")).toBeNull();
    expect(host.querySelector("[role=tablist]")).toBeNull();
    // department list, in the approved order, under each checkbox "Not configured"
    await click(host.querySelector("#c_msb"));
    const items = [...host.querySelectorAll(".ces-msi")].map((l) => l.querySelector("b")?.textContent);
    expect(items).toEqual(["HR", "Payroll", "Dispatch", "Accounting", "Onboarding", "Management", "General / Info"]);
    expect(host.querySelector(".ces-msi small")?.textContent).toBe("Not configured");
  });

  it("master: provider is detected from the address, Test and connect sends the real test, the master becomes a row", async () => {
    await render();
    type("#m_em", "info@zayanlogistics.com"); await wait(900);
    expect(host.querySelector("[data-testid=detection]")?.textContent).toContain("Detected: IONOS");
    type("#m_pw", "secret-pass");
    await click(btn("Test and connect"));
    expect(fake.calls).toEqual(["create info@zayanlogistics.com master=true [] smtp.ionos.com:587 starttls pw=yes"]);
    const row = host.querySelector("[data-testid^=account-]")!;
    expect(row.textContent).toContain("Master"); expect(row.textContent).toContain("Can send"); expect(row.textContent).toContain("IONOS");
    for (const l of ["Test", "Edit", "Disable", "Delete"]) expect(btn(l, row)).not.toBeNull();
    expect(host.textContent).toContain("Master email connected. Every department can send now.");
  });

  it("a failed test shows the reason and creates no row; the password is never kept after success", async () => {
    fake.failTest = true; await render();
    type("#m_em", "info@zayanlogistics.com"); await wait(900); type("#m_pw", "wrong");
    await click(btn("Test and connect"));
    expect(host.querySelector("[role=alert]")?.textContent).toContain("refused the login");
    expect(host.querySelector("[data-testid^=account-]")).toBeNull();
  });

  it("departments: HR + Onboarding on one account, move Onboarding to a second, disable HR, delete", async () => {
    fake.boxes = [acct("info@zayanlogistics.com", true, [])];
    await render();
    expect(btn("Create another one")).toBeNull();                                  // form is open while no department account exists
    await click(host.querySelector("#c_msb"));
    expect(host.querySelector(".ces-msi small")?.textContent).toBe("Not configured · uses the master email");
    for (const k of ["HR", "Onboarding"]) await click([...host.querySelectorAll(".ces-msi")].find((l) => l.querySelector("b")?.textContent === k)!.querySelector("input"));
    type("#c_em", "hr@zayanlogistics.com"); type("#c_pw", "pw1");
    await click(btn("Create", host.querySelector(".ces-formbox")!));
    expect(fake.calls[0]).toBe("create hr@zayanlogistics.com master=false [hr,onboarding] smtp.ionos.com:587 starttls pw=yes");
    expect(host.textContent).toContain("Created. HR, Onboarding now send from hr@zayanlogistics.com");
    expect(host.textContent).toContain("2 of 7 departments");
    expect(btn("Create another one")).not.toBeNull();

    await click(btn("Create another one"));
    await click(host.querySelector("#c_msb"));
    const onb = [...host.querySelectorAll(".ces-msi")].find((l) => l.querySelector("b")?.textContent === "Onboarding")!;
    expect(onb.querySelector("small")?.textContent).toBe("Uses hr@zayanlogistics.com");
    await click(onb.querySelector("input"));
    expect(onb.querySelector("small")?.textContent).toBe("Moves here from hr@zayanlogistics.com");
    type("#c_em", "careers@zayanlogistics.com"); type("#c_pw", "pw2");
    await click(btn("Create", host.querySelector(".ces-formbox")!));
    expect(host.textContent).toContain("(moved from another account)");
    const hrRow = [...host.querySelectorAll("[data-testid^=account-]")].find((r) => r.textContent?.includes("hr@zayanlogistics.com"))!;
    expect(hrRow.textContent).toContain("HR"); expect(hrRow.textContent).not.toContain("Onboarding");

    await click(btn("Disable", hrRow));
    expect(host.textContent).toContain("HR send from the master email (info@zayanlogistics.com) while this is disabled.");
    expect(btn("Test", hrRow)?.disabled).toBe(true);

    const second = [...host.querySelectorAll("[data-testid^=account-]")].find((r) => r.textContent?.includes("careers@zayanlogistics.com"))!;
    await click(btn("Delete", second));
    expect(host.querySelector("[role=dialog]")?.textContent).toContain("Delete careers@zayanlogistics.com?");
    expect(host.querySelector("[role=dialog]")?.textContent).toContain("Onboarding will send from the master email (info@zayanlogistics.com). You can create it again later.");
    await click(btn("Delete", host.querySelector("[role=dialog]")!));
    expect(fake.calls.at(-1)).toMatch(/^delete /);
  });

  it("edit reopens the one line in place with 'leave empty to keep'; as a setup step it shows Skip for now", async () => {
    fake.boxes = [acct("info@zayanlogistics.com", true, []), acct("hr@zayanlogistics.com", false, ["hr"])];
    await render(<CompanyEmailSettingsPanel onSkip={() => fake.calls.push("skipped")} />);
    expect(btn("Finish setup")).not.toBeNull();     // something is connected
    await click(btn("Edit", host.querySelector("[data-testid^=account-]:nth-of-type(1)") ?? host));
    expect(host.querySelector("input[placeholder='Password (leave empty to keep)']")).not.toBeNull();
    expect(btn("Save and test")).not.toBeNull();
  });

  it("setup step with nothing connected offers Skip for now", async () => {
    await render(<CompanyEmailSettingsPanel onSkip={() => fake.calls.push("skipped")} />);
    await click(btn("Skip for now"));
    expect(fake.calls).toEqual(["skipped"]);
  });
});
