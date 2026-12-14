import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = {
  checkSlugAvailability: vi.fn(),
  checkSignupEmailAvailability: vi.fn(),
  checkSignupPhoneAvailability: vi.fn(),
  signup: vi.fn(),
  verifyOtp: vi.fn(),
  resendOtp: vi.fn(),
  getSignupStatus: vi.fn(),
  resumeSignup: vi.fn(),
  getSignupDraft: vi.fn(),
  changeSignupSlug: vi.fn(),
  retryProvisioning: vi.fn(),
  cancelSignup: vi.fn(),
  consumeWorkspaceIntakeToken: vi.fn(),
  getWorkspaceIntakeSession: vi.fn(),
};

vi.mock("../api", () => ({
  checkSlugAvailability: (...a: unknown[]) => api.checkSlugAvailability(...a),
  checkSignupEmailAvailability: (...a: unknown[]) => api.checkSignupEmailAvailability(...a),
  checkSignupPhoneAvailability: (...a: unknown[]) => api.checkSignupPhoneAvailability(...a),
  signup: (...a: unknown[]) => api.signup(...a),
  verifyOtp: (...a: unknown[]) => api.verifyOtp(...a),
  resendOtp: (...a: unknown[]) => api.resendOtp(...a),
  getSignupStatus: (...a: unknown[]) => api.getSignupStatus(...a),
  resumeSignup: (...a: unknown[]) => api.resumeSignup(...a),
  getSignupDraft: (...a: unknown[]) => api.getSignupDraft(...a),
  changeSignupSlug: (...a: unknown[]) => api.changeSignupSlug(...a),
  retryProvisioning: (...a: unknown[]) => api.retryProvisioning(...a),
  cancelSignup: (...a: unknown[]) => api.cancelSignup(...a),
  consumeWorkspaceIntakeToken: (...a: unknown[]) => api.consumeWorkspaceIntakeToken(...a),
  getWorkspaceIntakeSession: (...a: unknown[]) => api.getWorkspaceIntakeSession(...a),
}));
vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({ authReady: true, isAuthenticated: false, session: null }),
}));
vi.mock("../tenant", () => ({ getTenantSlugFromHost: () => null }));

import LandingPage from "./LandingPage";
import SignupPage from "./SignupPage";

const SESSION = {
  selected_package_code: "FREE_TRIAL",
  first_name: "Ann",
  last_name: "Owner",
  email: "ann@example.com",
  phone_number: "+15551234567",
  company_name: "Ann Freight Inc",
};

const wait = (ms: number) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });
const buttons = (label: string) =>
  Array.from(document.querySelectorAll("button")).filter((b) => b.textContent?.trim() === label) as HTMLButtonElement[];

function setInput(el: HTMLInputElement, value: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  setter.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

describe("SignupPage errors and cancel", () => {
  let root: Root;
  let host: HTMLDivElement;

  beforeEach(() => {
    vi.clearAllMocks();
    api.getWorkspaceIntakeSession.mockResolvedValue(SESSION);
    api.getSignupDraft.mockResolvedValue({ active: false });
    api.checkSlugAvailability.mockResolvedValue({ available: true });
    api.checkSignupEmailAvailability.mockResolvedValue({ available: true });
    api.checkSignupPhoneAvailability.mockResolvedValue({ available: true });
    api.resumeSignup.mockRejectedValue(new Error("none"));
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
    Element.prototype.scrollIntoView = vi.fn();
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
  });

  async function render() {
    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/create-workspace"]}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/create-workspace" element={<SignupPage publicWorkspaceEntry />} />
            <Route path="/workspace-intake" element={<div data-testid="intake">intake</div>} />
          </Routes>
        </MemoryRouter>,
      );
    });
    await wait(50);
  }

  async function fillAndSubmit() {
    const slug = document.querySelector('input[placeholder="e.g. amir-logistics"]') as HTMLInputElement;
    await act(async () => { setInput(slug, "ann-freight"); });
    // the owner's address is required before "Send OTP" runs; the page only calls the API once it is complete
    const byId = (id: string) => document.getElementById(id) as HTMLInputElement;
    await act(async () => {
      setInput(byId("owner_street"), "12 Owner Lane");
      setInput(byId("owner_city"), "Brampton");
      setInput(byId("owner_region"), "ON");
      const country = document.getElementById("owner_country") as HTMLSelectElement;
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!.call(country, "CA");
      country.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await act(async () => { setInput(byId("owner_postal"), "L6Y 1A1"); });
    await act(async () => { (document.getElementById("accept_terms") as HTMLInputElement).click(); });
    await wait(700); // slug / email / phone availability checks are debounced
    await act(async () => { buttons("Send OTP")[0].click(); });
    await wait(50);
  }

  it("cancel signup goes to the home page with the notice", async () => {
    api.getSignupDraft.mockResolvedValue({ active: true, email: "ann@example.com", workspace_slug: "ann-freight" });
    api.cancelSignup.mockResolvedValue(undefined);
    await render();
    expect(buttons("Cancel signup").length).toBe(1);
    await act(async () => { buttons("Cancel signup")[0].click(); });
    expect(document.querySelector('[data-testid="cancel-confirm"]')!.textContent).toContain("will be discarded");
    expect(api.cancelSignup).not.toHaveBeenCalled();                      // nothing happens until the owner confirms
    await act(async () => { buttons("Discard signup")[0].click(); });
    await wait(50);
    expect(api.cancelSignup).toHaveBeenCalledTimes(1);
    expect(document.body.textContent).toContain("Signup cancelled. You can start again any time.");
    expect(buttons("Cancel signup").length).toBe(0); // left the signup screen
  });

  it("a failed cancel stays on the page and shows the error", async () => {
    api.getSignupDraft.mockResolvedValue({ active: true, email: "ann@example.com", workspace_slug: "ann-freight" });
    api.cancelSignup.mockRejectedValue(new Error("Cancel failed: server down"));
    await render();
    await act(async () => { buttons("Cancel signup")[0].click(); });
    await act(async () => { buttons("Discard signup")[0].click(); });
    await wait(50);
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("Cancel failed: server down");
    expect(buttons("Cancel signup").length).toBe(1);
  });

  it.each([
    [403, "Please start from the link we emailed you."],
    [400, "Your signup session expired. Please start again."],
    [409, "That web address was just taken. Please choose another web address."],
  ])("POST /signup %i is shown on the page", async (status, message) => {
    api.signup.mockRejectedValue(Object.assign(new Error(message), { status }));
    await render();
    await fillAndSubmit();
    expect(api.signup).toHaveBeenCalledTimes(1);
    const alert = document.querySelector('[role="alert"]');
    expect(alert?.textContent).toContain(message);
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled();
    // 403 / session expired offer a way out; a taken slug does not
    expect(buttons("Start again").length).toBe(status === 409 ? 0 : 1);
  });

  it("Start again leads back to the intake form", async () => {
    api.signup.mockRejectedValue(Object.assign(new Error("Please start from the link we emailed you."), { status: 403 }));
    await render();
    await fillAndSubmit();
    await act(async () => { buttons("Start again")[0].click(); });
    expect(document.querySelector('[data-testid="intake"]')).not.toBeNull();
  });

  it("verify and resend errors are shown, and an expired session returns to the form", async () => {
    api.getSignupDraft.mockResolvedValue({ active: true, email: "ann@example.com", workspace_slug: "ann-freight" });
    api.resendOtp.mockRejectedValue(
      Object.assign(new Error(JSON.stringify({ detail: "Your signup session expired. Please start again." })), { status: 400 }),
    );
    await render();
    const resend = buttons("Resend code")[0] ?? buttons("Resend OTP")[0];
    expect(resend).toBeTruthy();
    await act(async () => { resend.click(); });
    await wait(50);
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("Your signup session expired. Please start again.");
    expect(buttons("Send OTP").length).toBe(1); // back on the signup form
  });

  it("keeping the signup in the confirmation does not cancel anything", async () => {
    api.getSignupDraft.mockResolvedValue({ active: true, email: "ann@example.com", workspace_slug: "ann-freight" });
    await render();
    await act(async () => { buttons("Cancel signup")[0].click(); });
    await act(async () => { buttons("Keep signing up")[0].click(); });
    expect(api.cancelSignup).not.toHaveBeenCalled();
    expect(document.querySelector('[data-testid="cancel-confirm"]')).toBeNull();
  });

  it("second page: the verified email is shown once as text, with no email boxes and no availability request", async () => {
    await render();
    expect(document.querySelectorAll('input[type="email"]').length).toBe(0);
    const v = document.querySelector('[data-testid="verified-email"]')!;
    expect(v.textContent).toContain("ann@example.com");
    expect(v.textContent).toContain("Email link verified");
    expect(document.body.textContent).not.toContain("Confirm email");
    await wait(700);
    expect(api.checkSignupEmailAvailability).not.toHaveBeenCalled();
  });
});
