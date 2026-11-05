import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const apiMocks = vi.hoisted(() => ({
  putRbacMemberPolicies: vi.fn(),
  putRbacMemberLimits: vi.fn(),
}));

vi.mock("../../api/rbacAdmin", async (importOriginal) => {
  const orig = await importOriginal<typeof import("../../api/rbacAdmin")>();
  return {
    ...orig,
    putRbacMemberPolicies: apiMocks.putRbacMemberPolicies,
    putRbacMemberLimits: apiMocks.putRbacMemberLimits,
  };
});

import UserHubAccessTab from "./UserHubAccessTab";
import { RbacApiError } from "../../api/rbacAdmin";

const matrix = {
  items: [
    {
      id: "l_rates",
      area: "Loads",
      name: "Rates & revenue",
      description: "",
      type: "L",
      tag: null,
      known_gap: false,
    },
    {
      id: "l_stops",
      area: "Loads",
      name: "Stops",
      description: "",
      type: "L",
      tag: null,
      known_gap: false,
    },
    {
      id: "a_users",
      area: "Admin",
      name: "Users",
      description: "",
      type: "X",
      tag: null,
      known_gap: false,
    },
  ],
  policies: [
    {
      id: 10,
      name: "Dispatcher",
      description: null,
      kind: "system",
      locked: true,
      cells: {},
      member_count: 1,
      updated_at: "2026-01-01T00:00:00Z",
    },
    {
      id: 11,
      name: "Fuel – View",
      description: null,
      kind: "system",
      locked: true,
      cells: {},
      member_count: 0,
      updated_at: "2026-01-01T00:00:00Z",
    },
  ],
  known_gaps: [],
};

const member = {
  member_source: "platform",
  member_id: 42,
  name: "Test User",
  email: "test@example.test",
  role: "TENANT_MEMBER",
  bypass: false,
  policy_ids: [10],
  limits: { l_rates: "View" },
};

const effective = {
  items: {
    l_rates: { value: "View", capped: true, source_policies: ["Dispatcher"] },
    l_stops: { value: "Edit", capped: false, source_policies: ["Dispatcher"] },
  },
  capability_pairs: [],
};

describe("UserHubAccessTab", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    apiMocks.putRbacMemberPolicies.mockReset();
    apiMocks.putRbacMemberLimits.mockReset();
    apiMocks.putRbacMemberPolicies.mockResolvedValue({ ok: true });
    apiMocks.putRbacMemberLimits.mockResolvedValue({ ok: true });
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  const renderTab = async () => {
    await act(async () => {
      root.render(
        <UserHubAccessTab
          displayName="Test User"
          member={member}
          matrix={matrix}
          effective={effective}
          canEdit
          onReload={async () => {}}
        />,
      );
    });
  };

  it("adds a policy via PUT member policies", async () => {
    await renderTab();
    const select = container.querySelector("select") as HTMLSelectElement;
    await act(async () => {
      select.value = "11";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    const addBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Add policy"),
    );
    expect(addBtn).toBeTruthy();
    await act(async () => {
      addBtn!.click();
    });
    expect(apiMocks.putRbacMemberPolicies).toHaveBeenCalledWith("platform", 42, [10, 11]);
  });

  it("removes a policy chip", async () => {
    await renderTab();
    const remove = container.querySelector('button[aria-label="Remove Dispatcher policy"]');
    expect(remove).toBeTruthy();
    await act(async () => {
      remove!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(apiMocks.putRbacMemberPolicies).toHaveBeenCalledWith("platform", 42, []);
  });

  it("shows friendly message for MEMBER_CANNOT_BE_LIMITED", async () => {
    apiMocks.putRbacMemberLimits.mockRejectedValue(
      new RbacApiError(422, "Owner/admin members cannot be limited", "MEMBER_CANNOT_BE_LIMITED"),
    );
    await renderTab();
    const removeLimit = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Remove limit"),
    );
    await act(async () => {
      removeLimit!.click();
    });
    expect(container.textContent).toMatch(/cannot have permission limits/i);
  });
});
