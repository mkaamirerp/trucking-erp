import { describe, expect, it } from "vitest";
import { mergeDispatchV31Search, parseDispatchV31FocusTripId } from "./dispatchV31TripFocus";

describe("dispatch v31 cold deep link query", () => {
  it("parses trip_id together with dispatch_v31 on first load URL", () => {
    const search = "?dispatch_v31=1&trip_id=901";
    expect(parseDispatchV31FocusTripId(search)).toBe(901);
    expect(mergeDispatchV31Search(search, 901)).toBe("?dispatch_v31=1&trip_id=901");
  });

  it("clears trip_id while preserving dispatch flag", () => {
    expect(mergeDispatchV31Search("?dispatch_v31=1&trip_id=901", null)).toBe("?dispatch_v31=1");
  });
});
