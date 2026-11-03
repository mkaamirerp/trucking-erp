import type { TripDetail } from "@/api";
import { isOperationalMovementJobType } from "@/dispatch/operationalMovementTrip";

/** Execution-boundary confirm: package flow is out of scope for this UI slice. */
export const START_TRIP_CONFIRM_MESSAGE =
  "Start Trip begins execution (trip moves to in progress).\n\nDriver package tracking is future in this slice—not started or implied by this action.\n\nThis does not change Load.status, custody, or payroll.\n\nContinue?";

export function isPlannedOpenForMembership(d: TripDetail): boolean {
  return (d.status || "").toLowerCase() === "planned" && d.cancelled_at == null;
}

export function assignmentEditable(d: TripDetail): boolean {
  return d.cancelled_at == null && (d.status || "").toLowerCase() !== "in_progress";
}

export function canStartExecution(d: TripDetail): boolean {
  return d.cancelled_at == null && (d.status || "").toLowerCase() === "assigned";
}

export function canCancelTrip(d: TripDetail): boolean {
  return d.status === "planned" && d.cancelled_at == null;
}

export function nextActionSummary(t: {
  status: string;
  cancelled_at?: string | null;
  driver_id?: number | null;
  job_type?: string | null;
}): string {
  const st = (t.status || "").toLowerCase();
  if (t.cancelled_at) return "Cancelled";
  if (isOperationalMovementJobType(t.job_type)) {
    if (st === "planned" && !t.driver_id) return "Assign driver and equipment";
    if (st === "planned" && t.driver_id) return "Finish assignment";
    if (st === "assigned") return "Start movement";
    if (st === "in_progress") return "Complete when driver finishes";
    if (st === "completed") return "Completed";
    return "—";
  }
  if (st === "planned" && !t.driver_id) return "Needs assignment";
  if (st === "planned" && t.driver_id) return "Ready to send package";
  if (st === "assigned") return "Ready to start";
  if (st === "in_progress") return "In progress";
  if (st === "completed") return "Completed";
  return "—";
}

/** Resolve trip id from load card tripline click — prefer list trip, fall back to membership id. */
export function resolveFocusTripId(candidate: number | null | undefined): number | null {
  if (candidate == null || !Number.isFinite(candidate) || candidate < 1) return null;
  return candidate;
}
