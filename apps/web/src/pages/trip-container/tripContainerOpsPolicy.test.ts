import { describe, expect, it } from "vitest";
import {
  assignmentEditable,
  canCancelTrip,
  canStartExecution,
  isPlannedOpenForMembership,
  nextActionSummary,
  resolveFocusTripId,
} from "./tripContainerOpsPolicy";

const base = (overrides: Partial<{ status: string; cancelled_at: string | null; person_id: number | null; job_type: string | null }> = {}) =>
  ({
    status: "planned",
    cancelled_at: null,
    person_id: null,
    job_type: "freight",
    ...overrides,
  }) as Parameters<typeof canStartExecution>[0];

describe("tripContainerOpsPolicy", () => {
  it("membership open only for planned non-cancelled", () => {
    expect(isPlannedOpenForMembership(base())).toBe(true);
    expect(isPlannedOpenForMembership(base({ status: "assigned" }))).toBe(false);
    expect(isPlannedOpenForMembership(base({ cancelled_at: "2020-01-01T00:00:00Z" }))).toBe(false);
  });

  it("start execution only when assigned", () => {
    expect(canStartExecution(base({ status: "assigned" }))).toBe(true);
    expect(canStartExecution(base({ status: "planned" }))).toBe(false);
    expect(canStartExecution(base({ status: "assigned", cancelled_at: "x" }))).toBe(false);
  });

  it("cancel only planned", () => {
    expect(canCancelTrip(base())).toBe(true);
    expect(canCancelTrip(base({ status: "assigned" }))).toBe(false);
  });

  it("assignment editable except in_progress and cancelled", () => {
    expect(assignmentEditable(base({ status: "planned" }))).toBe(true);
    expect(assignmentEditable(base({ status: "in_progress" }))).toBe(false);
  });

  it("next action reflects operational movement", () => {
    expect(nextActionSummary({ status: "assigned", job_type: "yard_move" })).toBe("Start movement");
  });

  it("resolveFocusTripId validates numeric id", () => {
    expect(resolveFocusTripId(42)).toBe(42);
    expect(resolveFocusTripId(0)).toBe(null);
    expect(resolveFocusTripId(null)).toBe(null);
  });
});
