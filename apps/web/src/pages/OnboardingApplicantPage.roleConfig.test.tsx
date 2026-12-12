import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import roleConfigs from "./__fixtures__/applicationRoleConfig.json";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const getApp = vi.fn();
vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return {
    ...actual,
    getPersonApplicationByOnboardingToken: (...a: unknown[]) => getApp(...a),
    buildApplicantApplicationEventsUrl: () => "",
    savePersonApplicationIntake: vi.fn(),
  };
});
vi.stubGlobal("EventSource", class { close() {} addEventListener() {} onmessage = null; onerror = null; });

import OnboardingApplicantPage from "./OnboardingApplicantPage";

function application(type: "DRIVER" | "DISPATCHER", intake: Record<string, unknown> = {}) {
  return {
    id: 501, tenant_id: 1, status: "DRAFT", application_type: type, requested_role_code: type,
    email: "priya.raman@example.com",
    intake_payload: { email: "priya.raman@example.com", step: "dl_upload", form_country_default: "CA", ...intake },
    role_config: (roleConfigs as Record<string, unknown>)[type],
  };
}

const text = () => document.body.textContent ?? "";
const byLabel = (label: string) => document.querySelector(`[aria-label="${label}"]`) as HTMLInputElement | HTMLSelectElement | null;

describe("applicant application per role config", () => {
  let root: Root;
  let host: HTMLDivElement;

  async function open(type: "DRIVER" | "DISPATCHER") {
    getApp.mockResolvedValue(application(type));
    await act(async () => {
      root.render(<MemoryRouter initialEntries={["/onboarding?token=tok"]}><OnboardingApplicantPage /></MemoryRouter>);
    });
    await act(async () => { await new Promise((r) => setTimeout(r, 30)); });
  }

  beforeEach(() => {
    getApp.mockReset();
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
  });
  afterEach(() => { act(() => root.unmount()); host.remove(); });

  it("DRIVER keeps today's step 1: no 'no licence' checkbox, CDL class asked, DL heading", async () => {
    await open("DRIVER");
    expect(byLabel("I don't have a driver's licence")).toBeNull();
    expect(text()).toContain("CDL Class");
    expect(text()).toContain("Applicant Details From DL");
    expect(text()).not.toContain("photo ID");
  });

  it("DISPATCHER: renamed step, checkbox, ID heading, class optional, Canada only", async () => {
    await open("DISPATCHER");
    expect(text()).toContain("Driver's licence or photo ID");
    expect(byLabel("I don't have a driver's licence")).not.toBeNull();
    expect(text()).toContain("Applicant details from ID");
    expect(text()).toContain("(optional)");
    expect(text()).toContain("Canada");
    expect(text()).not.toContain("United States");
  });

  it("DISPATCHER: ticking the box replaces the licence block with the photo ID block", async () => {
    await open("DISPATCHER");
    await act(async () => { byLabel("I don't have a driver's licence")!.click(); });
    const type = byLabel("Type of photo ID") as HTMLSelectElement;
    expect(type).not.toBeNull();
    expect(Array.from(type.options).map((o) => o.textContent).filter(Boolean)).toEqual([
      "Select", "Ontario Photo Card", "Other provincial photo card", "Passport", "Permanent resident card", "Health card with photo (Quebec)",
    ]);
    expect(byLabel("Issued by")).not.toBeNull();
    expect(byLabel("ID number")).not.toBeNull();
    expect(text()).toContain("Front of photo ID *");
    expect(text()).toContain("Back of photo ID *");
    expect(text()).not.toContain("License Details");
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!;
      set.call(type, "passport");
      type.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(text()).toContain("not needed for a passport");
  });
});
