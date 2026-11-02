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

/** Operator copy: simple execution path; equipment stays on F-02 confirm/drop only. */
export const OPERATIONAL_TRIP_EXECUTION_NOTE =
  "Start when the driver begins the movement. Complete when the movement is done — no stop or custody checklist. " +
  "Completing the trip does not unhook the trailer. Physical hook changes use equipment confirm/drop only; " +
  "planning another trip does not change current attachments.";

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

/** Thrown when POST /trips succeeded but PUT …/assignment failed (movement trip already exists). */
export class OperationalTripAssignmentPartialError extends Error {
  readonly tripId: number;
  readonly tripNumber: string | null;
  readonly assignmentError: unknown;

  constructor(tripId: number, tripNumber: string | null | undefined, assignmentError: unknown) {
    const label = (tripNumber ?? "").trim() || `#${tripId}`;
    const reason =
      assignmentError instanceof Error && assignmentError.message.trim()
        ? assignmentError.message.trim()
        : "Assignment could not be saved.";
    super(
      `Trip ${label} was created, but saving driver/truck/trailer failed: ${reason} Open that trip to finish assignment — do not create another trip.`,
    );
    this.name = "OperationalTripAssignmentPartialError";
    this.tripId = tripId;
    this.tripNumber = (tripNumber ?? "").trim() || null;
    this.assignmentError = assignmentError;
  }
}

export function isOperationalTripAssignmentPartialError(
  err: unknown,
): err is OperationalTripAssignmentPartialError {
  return err instanceof OperationalTripAssignmentPartialError;
}

export type SaveOperationalTripInput = {
  job_type: OperationalMovementJobType;
  movement_origin: string;
  movement_destination: string;
  planned_start_at: string;
  driver_id: number;
  truck_id: number;
  trailer_id: number | null;
};

/** Create movement trip then assign; surfaces partial failure without a second POST /trips. */
export async function saveOperationalTripWithAssignment(
  input: SaveOperationalTripInput,
): Promise<import("@/api").TripDetail> {
  const { createPlannedTrip, updateTripAssignment } = await import("@/api");
  const trip = await createPlannedTrip({
    job_type: input.job_type,
    load_ids: [],
    movement_origin: input.movement_origin,
    movement_destination: input.movement_destination,
    planned_start_at: input.planned_start_at,
    expected_completion_at: null,
    driver_id: input.driver_id,
    truck_id: input.truck_id,
    trailer_id: input.trailer_id,
  });
  try {
    return await updateTripAssignment(trip.id, {
      driver_id: input.driver_id,
      truck_id: input.truck_id,
      trailer_id: input.trailer_id,
    });
  } catch (assignmentError) {
    throw new OperationalTripAssignmentPartialError(trip.id, trip.trip_number, assignmentError);
  }
}

/** Retry assignment only for a trip created during partial failure recovery. */
export async function retryOperationalTripAssignment(
  tripId: number,
  payload: { driver_id: number; truck_id: number; trailer_id: number | null },
): Promise<import("@/api").TripDetail> {
  const { updateTripAssignment } = await import("@/api");
  return updateTripAssignment(tripId, payload);
}
