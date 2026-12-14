// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const st = vi.hoisted(() => ({ status: null as any, sent: [] as string[] }));
vi.mock("../api", () => ({
  getRecoveryStatus: async () => st.status,
  sendRecoveryRequest: async (k: string) => { st.sent.push(k); return { ok: true, message: "Your request was sent to TruckERP support. Nothing was changed yet; support will contact you." }; },
}));
import AccountRecoveryPage from "./AccountRecoveryPage";

let host: HTMLDivElement; let root: Root;
const base = { company: "Zayan Logistics", support_email: "support@truckerp.me", support_phone: null, billing_guidance: "For billing, trial or payment questions, contact TruckERP support with your company name." };
async function show() { await act(async () => { root.render(<AccountRecoveryPage />); }); await act(async () => { await new Promise((r) => setTimeout(r, 20)); }); }
beforeEach(() => { st.sent = []; host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); });

describe("Account recovery page (restricted company)", () => {
  it("closed: shows status, one reactivation request, billing guidance and a support contact; nothing is reactivated by viewing", async () => {
    st.status = { ...base, mode: "closed", general_status: "Closed", message: "This company account is closed.", actions: [{ kind: "reactivation", label: "Request reactivation" }] };
    await show();
    expect(host.querySelector("[data-testid=recovery-status]")!.textContent).toContain("Closed");
    expect(host.textContent).toContain("support@truckerp.me");
    expect(host.querySelector("[data-testid=recovery-billing]")!.textContent).toContain("billing");
    const btn = host.querySelector("[data-testid=recovery-action]") as HTMLButtonElement;
    expect(btn.textContent).toBe("Request reactivation");
    expect(st.sent).toEqual([]);
    await act(async () => { btn.click(); });
    await act(async () => { await new Promise((r) => setTimeout(r, 10)); });
    expect(st.sent).toEqual(["reactivation"]);
    expect(host.querySelector("[data-testid=recovery-request-sent]")!.textContent).toContain("Nothing was changed yet");
  });
  it("suspended: offers a suspension review, never a pay-and-reactivate button, and is not a dead end", async () => {
    st.status = { ...base, mode: "suspended", general_status: "Suspended", message: "This company is suspended.", actions: [{ kind: "review", label: "Ask support to review the suspension" }] };
    await show();
    expect(host.querySelector("[data-testid=recovery-action]")!.textContent).toContain("review the suspension");
    expect(host.textContent!.toLowerCase()).not.toMatch(/pay now|pay and reactivate|not available yet/);
    expect(host.textContent).toContain("support@truckerp.me");
  });
});
