import { describe, expect, it } from "vitest";
import { RbacApiError, stalePolicyUserMessage } from "./rbacAdmin";

describe("rbacAdmin", () => {
  it("stalePolicyUserMessage matches product copy", () => {
    expect(stalePolicyUserMessage()).toBe("Someone else changed this policy. Reloaded.");
  });

  it("RbacApiError carries code and status", () => {
    const err = new RbacApiError(409, "Policy was changed by someone else", "STALE_POLICY");
    expect(err.status).toBe(409);
    expect(err.code).toBe("STALE_POLICY");
  });
});
