import { describe, expect, it } from "vitest";
import {
  formatMovementRouteSummary,
  JOB_TYPE_YARD_MOVE,
  OPERATIONAL_MOVEMENT_JOB_LABELS,
} from "./operationalMovementTrip";

describe("operationalMovementTrip", () => {
  it("labels movement job types for dispatch UI", () => {
    expect(OPERATIONAL_MOVEMENT_JOB_LABELS[JOB_TYPE_YARD_MOVE]).toBe("Yard move");
  });

  it("formats origin and destination for trip list route strip", () => {
    expect(formatMovementRouteSummary("Toronto", "Hamilton")).toBe("Toronto → Hamilton");
  });
});
