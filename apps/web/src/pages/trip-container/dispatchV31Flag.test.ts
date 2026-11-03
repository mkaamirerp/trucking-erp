import { describe, expect, it } from "vitest";
import { isDispatchV31Enabled } from "./dispatchV31Flag";

describe("isDispatchV31Enabled", () => {
  it("is false by default", () => {
    expect(isDispatchV31Enabled("")).toBe(false);
    expect(isDispatchV31Enabled("?foo=1")).toBe(false);
  });

  it("is true when dispatch_v31=1", () => {
    expect(isDispatchV31Enabled("?dispatch_v31=1")).toBe(true);
    expect(isDispatchV31Enabled("/trips/container?dispatch_v31=1&x=2")).toBe(true);
    expect(isDispatchV31Enabled("?dispatch_v31=1&trip_id=901")).toBe(true);
  });
});
