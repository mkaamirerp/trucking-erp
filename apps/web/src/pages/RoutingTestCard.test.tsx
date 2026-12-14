import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({
  senders: {} as Record<string, string | null>, items: [] as any[], sent: [] as any[], changeOnNextSend: false, rejectSend: "" as string, nextId: 1,
}));
const preview = (d: string) => ({ department: d, label: d, sender: fake.senders[d] ?? null, mailbox_id: 1, reason_code: "department_account", reason: `reason for ${d}`, can_send: !!fake.senders[d], fingerprint: `${d}|${fake.senders[d]}` });

vi.mock("../api", () => ({
  emailRoutingPreview: async (d: string) => preview(d),
  emailRoutingRecent: async () => ({ items: fake.items.map((i) => ({ ...i })) }),
  emailRoutingStatus: async (id: number) => ({ ...fake.items.find((i) => i.request_id === id), history: { requests: [{ attempts: [{ attempt_no: 1, outcome: "accepted", error_class: null, provider_code: "250", sender_address: "payroll@z.com" }] }] } }),
  emailRoutingSend: async (b: any) => {
    fake.sent.push(b);
    if (fake.rejectSend) throw new Error(JSON.stringify({ detail: { code: "rate_limited", message: fake.rejectSend } }));
    if (fake.changeOnNextSend) { fake.changeOnNextSend = false; fake.senders[b.department] = "info@z.com"; throw new Error(JSON.stringify({ detail: { code: "routing_changed", message: "changed", preview: preview(b.department) } })); }
    const id = fake.nextId++;
    fake.items.unshift({ request_id: id, department: b.department, department_label: b.department, state: "queued", state_label: "Queued", failed: false, in_progress: true, accepted: false, delivery_confirmed: false, reason: null, error: null, sender: fake.senders[b.department], to: b.to, created_at: "2026-12-14T15:00:00Z", finished_at: null, attempts: 0 });
    return { request_id: id, state: "queued", state_label: "Queued", sender: fake.senders[b.department], department: b.department };
  },
}));

import RoutingTestCard from "./RoutingTestCard";

let root: Root; let host: HTMLDivElement;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
beforeEach(() => { fake.senders = { hr: "payroll@z.com", accounting: "mk@gmail.com" }; fake.items = []; fake.sent = []; fake.changeOnNextSend = false; fake.rejectSend = ""; fake.nextId = 1; window.localStorage.clear(); host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); act(() => root.render(<div className="ces"><RoutingTestCard /></div>)); });
afterEach(() => { act(() => root.unmount()); host.remove(); });
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const click = async (el: Element | null) => { expect(el).not.toBeNull(); await act(async () => { (el as HTMLElement).click(); }); await flush(); };
const setValue = async (el: HTMLInputElement | HTMLSelectElement, v: string) => { await act(async () => { const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, v); el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true })); }); await flush(); };
const open = async () => { await click(host.querySelector("button[aria-expanded]")); };
const sendBtn = () => [...host.querySelectorAll("button")].find((b) => /send routing test|confirm and send/i.test(b.textContent ?? ""))!;

describe("Test department routing card", () => {
  it("is collapsed by default and opens on click", async () => {
    expect(host.querySelector("#ces-rtbody")).toBeNull();
    await open();
    expect(host.querySelector("#ces-rtbody")).not.toBeNull();
  });
  it("shows the resolved sender for the selected department and refreshes it on change", async () => {
    await open(); await flush();
    expect(host.querySelector("[data-testid=rt-sender]")!.textContent).toContain("payroll@z.com");
    await setValue(host.querySelector("select")!, "accounting");
    expect(host.querySelector("[data-testid=rt-sender]")!.textContent).toContain("mk@gmail.com");
    expect(host.querySelectorAll("option").length).toBe(6);
  });
  it("needs a valid recipient and a usable sender to enable Send", async () => {
    await open(); await flush();
    expect((sendBtn() as HTMLButtonElement).disabled).toBe(true);
    await setValue(host.querySelector("input")!, "not-an-address");
    expect((sendBtn() as HTMLButtonElement).disabled).toBe(true);
    await setValue(host.querySelector("input")!, "second@example.org");
    expect((sendBtn() as HTMLButtonElement).disabled).toBe(false);
    await setValue(host.querySelector("select")!, "dispatch");          // no usable sender
    expect((sendBtn() as HTMLButtonElement).disabled).toBe(true);
    expect(host.querySelector("[data-testid=rt-sender]")!.textContent).toContain("Cannot send");
  });
  it("sends with the previewed fingerprint and shows the queued result", async () => {
    await open(); await flush();
    await setValue(host.querySelector("input")!, "second@example.org");
    await click(sendBtn());
    expect(fake.sent).toEqual([{ department: "hr", to: "second@example.org", expected_fingerprint: "hr|payroll@z.com" }]);
    expect(host.querySelector("[data-testid=rt-results]")!.textContent).toContain("Queued");
  });
  it("when the sender changed since the preview it refreshes the preview and asks for confirmation before sending", async () => {
    await open(); await flush();
    await setValue(host.querySelector("input")!, "second@example.org");
    fake.changeOnNextSend = true;
    await click(sendBtn());
    expect(host.textContent).toContain("changed since you looked");
    expect(host.textContent).toContain("info@z.com");
    expect(fake.items.length).toBe(0);                                  // nothing was queued
    expect(sendBtn().textContent).toMatch(/confirm and send/i);
    await click(sendBtn());
    expect(fake.sent[1].expected_fingerprint).toBe("hr|info@z.com");
    expect(fake.items.length).toBe(1);
  });
  it("shows server refusals such as the rate limit", async () => {
    await open(); await flush();
    await setValue(host.querySelector("input")!, "second@example.org");
    fake.rejectSend = "Routing test limit reached (10 per minute per company). Try again shortly.";
    await click(sendBtn());
    expect(host.textContent).toContain("10 per minute");
  });
  it("distinguishes provider acceptance from delivery and keeps a failure until dismissed", async () => {
    fake.items = [
      { request_id: 2, department: "payroll", department_label: "Payroll", state: "rejected", state_label: "Rejected by the mail provider", failed: true, in_progress: false, accepted: false, resolved: false, delivery_confirmed: false, reason: null, error: "provider_rejected", sender: "payroll@z.com", to: "x@example.org", created_at: "2026-12-14T15:00:00Z", finished_at: null, attempts: 1 },
      { request_id: 1, department: "hr", department_label: "HR", state: "accepted", state_label: "Accepted by the mail provider", failed: false, in_progress: false, accepted: true, resolved: false, delivery_confirmed: false, reason: null, error: null, sender: "payroll@z.com", to: "x@example.org", created_at: "2026-12-14T14:00:00Z", finished_at: null, attempts: 1 },
    ];
    await open(); await flush();
    const t = host.querySelector("[data-testid=rt-results]")!.textContent!;
    expect(t).toContain("provider_rejected"); expect(t).toContain("stays here until you dismiss it");
    expect(t).toContain("can't confirm it reached the inbox");
    await click([...host.querySelectorAll("[data-testid=rt-2] button")].find((b) => b.textContent === "Dismiss")!);
    expect(host.querySelector("[data-testid=rt-2]")).toBeNull();
    expect(window.localStorage.getItem("ces-routing-test-dismissed")).toBe("[2]");
  });
  it("hides a failure once a later test for that department was accepted", async () => {
    fake.items = [{ request_id: 5, department: "hr", department_label: "HR", state: "rejected", state_label: "Rejected", failed: true, in_progress: false, accepted: false, resolved: true, delivery_confirmed: false, reason: null, error: "x", sender: "a@z.com", to: "x@example.org", created_at: "2026-12-14T15:00:00Z", finished_at: null, attempts: 1 }];
    await open(); await flush();
    expect(host.querySelector("[data-testid=rt-5]")).toBeNull();
  });
  it("shows the delivery history attempts on request", async () => {
    fake.items = [{ request_id: 1, department: "hr", department_label: "HR", state: "accepted", state_label: "Accepted by the mail provider", failed: false, in_progress: false, accepted: true, resolved: false, delivery_confirmed: false, reason: null, error: null, sender: "payroll@z.com", to: "x@example.org", created_at: "2026-12-14T14:00:00Z", finished_at: null, attempts: 1 }];
    await open(); await flush();
    await click([...host.querySelectorAll("button")].find((b) => b.textContent === "Delivery history")!);
    expect(host.querySelector("[data-testid=rt-detail]")!.textContent).toContain("Attempt 1: accepted");
  });
});
