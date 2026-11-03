import { describe, expect, it } from "vitest";
import { mergeDispatchV31Search, parseDispatchV31FocusTripId } from "./dispatchV31TripFocus";

describe("dispatchV31TripFocus", () => {
  it("parses trip_id from search", () => {
    expect(parseDispatchV31FocusTripId("?dispatch_v31=1&trip_id=55")).toBe(55);
    expect(parseDispatchV31FocusTripId("?dispatch_v31=1")).toBe(null);
    expect(parseDispatchV31FocusTripId("?trip_id=abc")).toBe(null);
  });

  it("merges trip_id into search", () => {
    expect(mergeDispatchV31Search("?dispatch_v31=1", 12)).toBe("?dispatch_v31=1&trip_id=12");
    expect(mergeDispatchV31Search("?dispatch_v31=1&trip_id=12", null)).toBe("?dispatch_v31=1");
  });
});
