import { describe, expect, it, vi } from "vitest";
import { DISCARD_MESSAGE, backdropClosesPanel, initialOpenSections, mayClose, openFilledSections } from "./fleetPanel";

describe("outside click and close", () => {
  it("an outside click never closes the panel", () => {
    expect(backdropClosesPanel()).toBe(false);
  });
  it("closes without asking when nothing was typed", () => {
    const confirmFn = vi.fn(() => false);
    expect(mayClose(false, confirmFn)).toBe(true);
    expect(confirmFn).not.toHaveBeenCalled();
  });
  it("asks before discarding typed data and respects the answer", () => {
    const no = vi.fn(() => false);
    expect(mayClose(true, no)).toBe(false);
    expect(no).toHaveBeenCalledWith(DISCARD_MESSAGE);
    expect(mayClose(true, () => true)).toBe(true);
  });
});

describe("accordions", () => {
  it("accordion 1 starts open, the optional sections closed", () => {
    expect(initialOpenSections(["required", "vehicle", "status"])).toEqual({ required: true, vehicle: false, status: false });
  });
  it("opens the sections that received filled values", () => {
    const open = initialOpenSections(["required", "vehicle", "registration"]);
    const next = openFilledSections(open, ["vin", "fuel_type", "registered_owner_name"], {
      vin: "required",
      fuel_type: "vehicle",
      registered_owner_name: "registration",
    });
    expect(next).toEqual({ required: true, vehicle: true, registration: true });
    expect(open.vehicle).toBe(false);
  });
});
