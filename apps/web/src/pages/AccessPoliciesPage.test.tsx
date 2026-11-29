import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const apiMocks = vi.hoisted(() => ({
  fetchRbacMatrix: vi.fn(),
  postRbacSeed: vi.fn(),
  postRbacPolicy: vi.fn(),
  putRbacPolicy: vi.fn(),
  fetchRbacAudit: vi.fn(),
}));

vi.mock("../api/rbacAdmin", () => ({
  ...apiMocks,
  RbacApiError: class RbacApiError extends Error {
    status: number;
    code?: string;
    constructor(status: number, message: string, code?: string) {
      super(message);
      this.status = status;
      this.code = code;
    }
  },
  stalePolicyUserMessage: () => "Someone else changed this policy. Reloaded.",
  policyLockedUserMessage: (m: string) => m || "This policy is locked.",
}));

import AccessPoliciesPage from "./AccessPoliciesPage";
import { RbacApiError } from "../api/rbacAdmin";

const sampleMatrix = {
  items: [
    {
      id: "l_stops",
      area: "Loads",
      name: "Stops & appointments",
      description: "Pickup and delivery",
      type: "L",
      tag: null,
      known_gap: false,
    },
    {
      id: "l_delete",
      area: "Loads",
      name: "Delete load",
      description: "Locked",
      type: "X",
      tag: null,
      known_gap: false,
    },
    {
      id: "l_rates",
      area: "Loads",
      name: "Rates",
      description: "Rates",
      type: "L",
      tag: null,
      known_gap: true,
    },
  ],
  policies: [
    {
      id: 1,
      name: "Admin",
      description: null,
      kind: "system",
      locked: true,
      cells: { l_stops: "Edit", l_rates: "Edit", l_delete: "Off" },
      member_count: 1,
      updated_at: "2026-01-01T00:00:00+00:00",
    },
    {
      id: 2,
      name: "Dispatcher",
      description: null,
      kind: "custom",
      locked: false,
      cells: { l_stops: "Edit", l_rates: "View", l_delete: "Off" },
      member_count: 2,
      updated_at: "2026-01-01T00:00:00+00:00",
    },
  ],
  known_gaps: [],
};

let root: Root | null = null;
let host: HTMLDivElement | null = null;

beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  apiMocks.fetchRbacMatrix.mockReset();
  apiMocks.postRbacSeed.mockReset();
  apiMocks.postRbacPolicy.mockReset();
  apiMocks.putRbacPolicy.mockReset();
  apiMocks.fetchRbacAudit.mockReset();
});

afterEach(() => {
  if (root && host) {
    act(() => root!.unmount());
    host.remove();
    root = null;
    host = null;
  }
});

async function renderPage() {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => {
    root!.render(<AccessPoliciesPage />);
  });
  await act(async () => {
    await Promise.resolve();
  });
}

describe("AccessPoliciesPage", () => {
  it("shows RBAC_NOT_INSTALLED message", async () => {
    apiMocks.fetchRbacMatrix.mockRejectedValue(
      new RbacApiError(503, "not installed", "RBAC_NOT_INSTALLED"),
    );
    await renderPage();
    expect(document.body.textContent).toContain("Contact support");
  });

  it("shows empty state and seeds default policies", async () => {
    apiMocks.fetchRbacMatrix.mockResolvedValue({ items: sampleMatrix.items, policies: [], known_gaps: [] });
    apiMocks.postRbacSeed.mockResolvedValue({ created: ["Admin"] });
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce({ items: sampleMatrix.items, policies: [], known_gaps: [] });
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce(sampleMatrix);
    await renderPage();
    expect(document.body.textContent).toContain("Set up default policies");
    const btn = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Set up default policies"),
    );
    expect(btn).toBeTruthy();
    await act(async () => {
      btn!.click();
      await Promise.resolve();
    });
    expect(apiMocks.postRbacSeed).toHaveBeenCalled();
  });

  it("renders matrix with known_gap tag and locks system Admin cells", async () => {
    apiMocks.fetchRbacMatrix.mockResolvedValue(sampleMatrix);
    await renderPage();
    expect(document.body.textContent).toContain("Not enforced yet");
    expect(document.body.textContent).toContain("Admin");
    const lockedButtons = Array.from(document.querySelectorAll("button")).filter(
      (b) => b.getAttribute("aria-label")?.includes("Locked.") && b.getAttribute("aria-label")?.includes("Admin"),
    );
    expect(lockedButtons.length).toBeGreaterThan(0);
  });

  it("cycles custom policy cell and opens review", async () => {
    apiMocks.fetchRbacMatrix.mockResolvedValue(sampleMatrix);
    await renderPage();
    const cell = Array.from(document.querySelectorAll("button")).find(
      (b) =>
        b.getAttribute("aria-label")?.includes("Dispatcher") &&
        b.getAttribute("aria-label")?.includes("Rates") &&
        b.getAttribute("aria-label")?.includes("Click to change"),
    );
    expect(cell).toBeTruthy();
    await act(async () => {
      cell!.click();
    });
    const reviewBtn = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Review & save"),
    );
    expect(reviewBtn).toBeTruthy();
    expect(reviewBtn!.hasAttribute("disabled")).toBe(false);
  });

  it("saves edited cells via putRbacPolicy", async () => {
    apiMocks.fetchRbacMatrix.mockResolvedValue(sampleMatrix);
    apiMocks.putRbacPolicy.mockResolvedValue({ ok: true });
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce(sampleMatrix);
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce(sampleMatrix);
    await renderPage();
    const cell = Array.from(document.querySelectorAll("button")).find(
      (b) =>
        b.getAttribute("aria-label")?.includes("Dispatcher") &&
        b.getAttribute("aria-label")?.includes("Rates") &&
        b.getAttribute("aria-label")?.includes("Click to change"),
    );
    await act(async () => {
      cell!.click();
    });
    const reviewBtn = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Review & save"),
    );
    await act(async () => {
      reviewBtn!.click();
    });
    const saveBtn = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Save changes"),
    );
    await act(async () => {
      saveBtn!.click();
      await Promise.resolve();
    });
    expect(apiMocks.putRbacPolicy).toHaveBeenCalledWith(
      2,
      expect.objectContaining({
        cells: expect.objectContaining({ l_rates: "Edit" }),
        expected_updated_at: sampleMatrix.policies[1].updated_at,
      }),
    );
  });

  it("shows stale policy toast and reloads matrix", async () => {
    apiMocks.fetchRbacMatrix.mockResolvedValue(sampleMatrix);
    apiMocks.putRbacPolicy.mockRejectedValue(
      new RbacApiError(409, "stale", "STALE_POLICY"),
    );
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce(sampleMatrix);
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce(sampleMatrix);
    await renderPage();
    const cell = Array.from(document.querySelectorAll("button")).find(
      (b) =>
        b.getAttribute("aria-label")?.includes("Dispatcher") &&
        b.getAttribute("aria-label")?.includes("Stops") &&
        b.getAttribute("aria-label")?.includes("Click to change"),
    );
    await act(async () => {
      cell!.click();
    });
    const reviewBtn = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Review & save"),
    );
    await act(async () => {
      reviewBtn!.click();
    });
    const saveBtn = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Save changes"),
    );
    await act(async () => {
      saveBtn!.click();
      await Promise.resolve();
    });
    expect(document.body.textContent).toContain("Someone else changed this policy");
    expect(apiMocks.fetchRbacMatrix.mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  it("copies a policy via postRbacPolicy", async () => {
    apiMocks.fetchRbacMatrix.mockResolvedValue(sampleMatrix);
    apiMocks.postRbacPolicy.mockResolvedValue({
      id: 99,
      name: "Dispatcher copy",
      description: null,
      kind: "custom",
      locked: false,
      cells: sampleMatrix.policies[1].cells,
      member_count: 0,
      updated_at: "2026-01-02T00:00:00+00:00",
    });
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce(sampleMatrix);
    apiMocks.fetchRbacMatrix.mockResolvedValueOnce({
      ...sampleMatrix,
      policies: [
        ...sampleMatrix.policies,
        {
          id: 99,
          name: "Dispatcher copy",
          description: null,
          kind: "custom",
          locked: false,
          cells: sampleMatrix.policies[1].cells,
          member_count: 0,
          updated_at: "2026-01-02T00:00:00+00:00",
        },
      ],
    });
    await renderPage();
    const copyBtn = Array.from(document.querySelectorAll("button")).find(
      (b) =>
        b.textContent?.trim() === "Copy" &&
        b.closest("th")?.textContent?.includes("Dispatcher"),
    );
    if (!copyBtn) {
      const header = Array.from(document.querySelectorAll("th")).find((th) =>
        /^Dispatcher$/.test((th.textContent || "").trim()),
      );
      const btn = header?.querySelector("button");
      expect(btn).toBeTruthy();
      await act(async () => {
        btn!.click();
        await Promise.resolve();
      });
    } else {
      await act(async () => {
        copyBtn.click();
        await Promise.resolve();
      });
    }
    expect(apiMocks.postRbacPolicy).toHaveBeenCalledWith(
      expect.objectContaining({ copy_from_policy_id: 2, name: "Dispatcher copy" }),
    );
  });
});
