import { describe, expect, it } from "vitest";
import {
  formatDispatchHomeAssignTripError,
  isLatestAssignmentHintRequest,
  TripAssignmentPartialError,
  validateDispatchHomeAssignment,
} from "./dispatchHomeAssignTrip";

describe("validateDispatchHomeAssignment", () => {
  it("requires driver, truck, and trailer", () => {
    expect(validateDispatchHomeAssignment({ personId: 1, truckId: 2, trailerId: 3 })).toBeNull();
    expect(validateDispatchHomeAssignment({ personId: null, truckId: 2, trailerId: 3 })).toMatch(
      /driver/i,
    );
    expect(validateDispatchHomeAssignment({ personId: 1, truckId: null, trailerId: 3 })).toMatch(
      /truck/i,
    );
    expect(validateDispatchHomeAssignment({ personId: 1, truckId: 2, trailerId: null })).toMatch(
      /trailer/i,
    );
  });
});

describe("formatDispatchHomeAssignTripError", () => {
  it("maps load reservation conflict codes", () => {
    const err = new Error(
      JSON.stringify({
        detail: { code: "LOAD_PLANNED_ON_OTHER_TRIP", detail: "Load already planned elsewhere" },
      }),
    );
    expect(formatDispatchHomeAssignTripError(err)).toBe("Load already planned elsewhere");
  });

  it("maps F-01 committed overlap", () => {
    const err = new Error(
      JSON.stringify({
        detail: {
          code: "TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP",
          detail: "Driver overlap",
        },
      }),
    );
    expect(formatDispatchHomeAssignTripError(err)).toBe("Driver overlap");
  });

  it("returns partial failure message unchanged", () => {
    const partial = new TripAssignmentPartialError(
      7,
      "T-7",
      new Error(JSON.stringify({ detail: { detail: "nope" } })),
    );
    expect(formatDispatchHomeAssignTripError(partial)).toBe(partial.message);
  });
});

describe("isLatestAssignmentHintRequest", () => {
  it("accepts only the latest sequence id", () => {
    expect(isLatestAssignmentHintRequest(3, 3)).toBe(true);
    expect(isLatestAssignmentHintRequest(2, 3)).toBe(false);
  });
});
