/** Dispatch CP3: non-freight operational trip job types (mirror backend constants). */

export const JOB_TYPE_EMPTY_TRAILER = "empty_trailer";
export const JOB_TYPE_YARD_MOVE = "yard_move";
export const JOB_TYPE_TRUCK_REPOSITION = "truck_reposition";

export const OPERATIONAL_MOVEMENT_JOB_TYPES = [
  JOB_TYPE_EMPTY_TRAILER,
  JOB_TYPE_YARD_MOVE,
  JOB_TYPE_TRUCK_REPOSITION,
] as const;

export type OperationalMovementJobType = (typeof OPERATIONAL_MOVEMENT_JOB_TYPES)[number];

export const OPERATIONAL_MOVEMENT_JOB_LABELS: Record<OperationalMovementJobType, string> = {
  [JOB_TYPE_EMPTY_TRAILER]: "Empty trailer",
  [JOB_TYPE_YARD_MOVE]: "Yard move",
  [JOB_TYPE_TRUCK_REPOSITION]: "Truck reposition",
};

export function isOperationalMovementJobType(jobType: string): jobType is OperationalMovementJobType {
  return (OPERATIONAL_MOVEMENT_JOB_TYPES as readonly string[]).includes(jobType);
}

export function formatMovementRouteSummary(
  origin: string | null | undefined,
  destination: string | null | undefined,
): string | null {
  const o = (origin ?? "").trim();
  const d = (destination ?? "").trim();
  if (!o && !d) return null;
  if (o && d) return `${o} → ${d}`;
  return o || d;
}

/** Parse `<input type="datetime-local">` value to ISO string for API, or null when empty. */
export function datetimeLocalInputToIso(value: string): string | null {
  const v = value.trim();
  if (!v) return null;
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return null;
  return d.toISOString();
}
