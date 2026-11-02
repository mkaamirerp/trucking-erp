/** Dispatch home: assign ready load → planned trip (uses createTripForLoadAssignment). */

export type DispatchHomeAssignmentSelection = {
  driverId: number | null;
  truckId: number | null;
  trailerId: number | null;
};

/** Thrown when POST /trips succeeded but PUT …/assignment failed (trip + load membership already exist). */
export class TripAssignmentPartialError extends Error {
  readonly tripId: number;
  readonly tripNumber: string | null;
  readonly assignmentError: unknown;

  constructor(tripId: number, tripNumber: string | null | undefined, assignmentError: unknown) {
    const label = (tripNumber ?? "").trim() || `#${tripId}`;
    const reason = formatDispatchHomeAssignTripError(assignmentError);
    super(
      `Trip ${label} was created with this load linked, but saving driver/truck/trailer failed: ${reason} Open that trip to finish assignment — do not create another trip for this load.`,
    );
    this.name = "TripAssignmentPartialError";
    this.tripId = tripId;
    this.tripNumber = (tripNumber ?? "").trim() || null;
    this.assignmentError = assignmentError;
  }
}

export function isTripAssignmentPartialError(err: unknown): err is TripAssignmentPartialError {
  return err instanceof TripAssignmentPartialError;
}

/** Ignore async assignment-hint responses superseded by a newer driver/truck selection. */
export function isLatestAssignmentHintRequest(requestId: number, latestRequestId: number): boolean {
  return requestId === latestRequestId;
}

export function validateDispatchHomeAssignment(
  selection: DispatchHomeAssignmentSelection,
): string | null {
  if (selection.driverId == null || selection.driverId <= 0) {
    return "Select a driver before assigning.";
  }
  if (selection.truckId == null || selection.truckId <= 0) {
    return "Select a truck before assigning.";
  }
  if (selection.trailerId == null || selection.trailerId <= 0) {
    return "Select a trailer before assigning.";
  }
  return null;
}

export function formatDispatchHomeAssignTripError(err: unknown): string {
  if (isTripAssignmentPartialError(err)) return err.message;
  if (!(err instanceof Error)) return "Could not assign load. Try again.";
  const raw = err.message?.trim() || "";
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    const detail = parsed.detail;
    if (detail && typeof detail === "object" && detail !== null && !Array.isArray(detail)) {
      const code = (detail as { code?: string }).code;
      const msg =
        typeof (detail as { detail?: unknown }).detail === "string"
          ? (detail as { detail: string }).detail
          : null;
      switch (code) {
        case "TRIP_NUMBER_PREFIX_NOT_CONFIGURED":
          return `${msg ?? "Trip number prefix is not configured."} Set it under Admin → Dispatch numbering.`;
        case "LOAD_ACTIVE_ON_OTHER_TRIP":
        case "LOAD_PLANNED_ON_OTHER_TRIP":
          return msg ?? "This load is already on another trip. Refresh the queue and open that trip.";
        case "DUPLICATE_TRIP_LOAD_MEMBERSHIP":
          return msg ?? "This load is already on this trip.";
        case "TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP":
        case "TRIP_EXECUTION_RESOURCE_CONFLICT":
          return msg ?? "That driver or equipment is already committed on another trip.";
        case "INVALID_ASSIGNMENT_TARGET":
          return msg ?? "Driver, truck, or trailer is not valid for assignment.";
        default:
          if (msg) return msg;
          break;
      }
    }
    if (typeof detail === "string") return detail;
  } catch {
    /* use raw */
  }
  if (raw.length > 0 && raw.length < 400) return raw;
  return "Could not assign load. Try again.";
}
