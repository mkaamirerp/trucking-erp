import { describe, expect, it } from "vitest";
import {
  formatDispatchHomeAssignTripError,
  validateDispatchHomeAssignment,
} from "./dispatchHomeAssignTrip";

describe("validateDispatchHomeAssignment", () => {
  it("requires driver, truck, and trailer", () => {
    expect(validateDispatchHomeAssignment({ driverId: 1, truckId: 2, trailerId: 3 })).toBeNull();
    expect(validateDispatchHomeAssignment({ driverId: null, truckId: 2, trailerId: 3 })).toMatch(
      /driver/i,
    );
    expect(validateDispatchHomeAssignment({ driverId: 1, truckId: null, trailerId: 3 })).toMatch(
      /truck/i,
    );
    expect(validateDispatchHomeAssignment({ driverId: 1, truckId: 2, trailerId: null })).toMatch(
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
});
