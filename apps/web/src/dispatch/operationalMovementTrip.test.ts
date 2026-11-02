import { describe, expect, it, vi, beforeEach } from "vitest";
import {
  OperationalTripAssignmentPartialError,
  formatMovementRouteSummary,
  retryOperationalTripAssignment,
  saveOperationalTripWithAssignment,
  JOB_TYPE_YARD_MOVE,
  OPERATIONAL_MOVEMENT_JOB_LABELS,
  OPERATIONAL_TRIP_EXECUTION_NOTE,
} from "./operationalMovementTrip";

vi.mock("@/api", () => ({
  createPlannedTrip: vi.fn(),
  updateTripAssignment: vi.fn(),
}));

import { createPlannedTrip, updateTripAssignment } from "@/api";

describe("operationalMovementTrip", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("labels movement job types for dispatch UI", () => {
    expect(OPERATIONAL_MOVEMENT_JOB_LABELS[JOB_TYPE_YARD_MOVE]).toBe("Yard move");
  });

  it("formats origin and destination for trip list route strip", () => {
    expect(formatMovementRouteSummary("Toronto", "Hamilton")).toBe("Toronto → Hamilton");
  });

  it("documents simple operational execution expectations", () => {
    expect(OPERATIONAL_TRIP_EXECUTION_NOTE).toMatch(/Complete when the movement is done/);
    expect(OPERATIONAL_TRIP_EXECUTION_NOTE).toMatch(/does not unhook the trailer/);
  });

  it("saveOperationalTripWithAssignment surfaces partial failure after create", async () => {
    vi.mocked(createPlannedTrip).mockResolvedValue({
      id: 701,
      trip_number: "MV10001",
    } as Awaited<ReturnType<typeof createPlannedTrip>>);
    vi.mocked(updateTripAssignment).mockRejectedValue(new Error("assignment failed"));

    await expect(
      saveOperationalTripWithAssignment({
        job_type: JOB_TYPE_YARD_MOVE,
        movement_origin: "A",
        movement_destination: "B",
        planned_start_at: "2026-11-03T14:00:00.000Z",
        driver_id: 1,
        truck_id: 2,
        trailer_id: 3,
      }),
    ).rejects.toMatchObject({ tripId: 701, tripNumber: "MV10001" });

    expect(createPlannedTrip).toHaveBeenCalledTimes(1);
    expect(updateTripAssignment).toHaveBeenCalledTimes(1);
  });

  it("retryOperationalTripAssignment calls update only", async () => {
    vi.mocked(updateTripAssignment).mockResolvedValue({ id: 701 } as Awaited<
      ReturnType<typeof updateTripAssignment>
    >);
    await retryOperationalTripAssignment(701, { driver_id: 1, truck_id: 2, trailer_id: 3 });
    expect(updateTripAssignment).toHaveBeenCalledWith(701, {
      driver_id: 1,
      truck_id: 2,
      trailer_id: 3,
    });
    expect(createPlannedTrip).not.toHaveBeenCalled();
  });
});
