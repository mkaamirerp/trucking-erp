/** Parse trip assignment 409 operational conflicts (dispatcher override flow). */

import { isTripAssignmentPartialError } from "@/dispatch/dispatchHomeAssignTrip";

export type TripAssignmentConflictRecord = {
  conflict_key: string;
  code: string;
  message: string;
  resource: string;
  resource_id?: number | null;
  peer_trip_id?: number | null;
  peer_trip_number?: string | null;
  physical_truck_id?: number | null;
};

export type TripAssignmentOperationalConflictDetail = {
  code: string;
  detail: string;
  override_eligible: boolean;
  conflicts: TripAssignmentConflictRecord[];
};

export type TripDispatcherOperationalOverridePayload = {
  reason: string;
  conflict_keys: string[];
};

export function parseTripAssignmentOperationalConflict(
  err: unknown,
): TripAssignmentOperationalConflictDetail | null {
  if (!(err instanceof Error)) return null;
  const status = (err as Error & { status?: number }).status;
  if (status !== 409) return null;
  try {
    const parsed = JSON.parse(err.message) as { detail?: unknown };
    const detail = parsed.detail;
    if (!detail || typeof detail !== "object" || Array.isArray(detail)) return null;
    const obj = detail as Record<string, unknown>;
    const code = typeof obj.code === "string" ? obj.code : "";
    const msg =
      typeof obj.detail === "string"
        ? obj.detail
        : "Operational conflict blocked this assignment.";
    const overrideEligible = obj.override_eligible === true;
    const rawConflicts = Array.isArray(obj.conflicts) ? obj.conflicts : [];
    const conflicts: TripAssignmentConflictRecord[] = rawConflicts
      .filter((c): c is Record<string, unknown> => !!c && typeof c === "object")
      .map((c) => ({
        conflict_key: String(c.conflict_key ?? ""),
        code: String(c.code ?? code),
        message: String(c.message ?? msg),
        resource: String(c.resource ?? ""),
        resource_id: typeof c.resource_id === "number" ? c.resource_id : null,
        peer_trip_id: typeof c.peer_trip_id === "number" ? c.peer_trip_id : null,
        peer_trip_number:
          typeof c.peer_trip_number === "string" ? c.peer_trip_number : null,
        physical_truck_id:
          typeof c.physical_truck_id === "number" ? c.physical_truck_id : null,
      }))
      .filter((c) => c.conflict_key.length > 0);
    if (!overrideEligible || conflicts.length === 0) return null;
    return {
      code,
      detail: msg,
      override_eligible: true,
      conflicts,
    };
  } catch {
    return null;
  }
}

export function formatOperationalConflictSummary(
  conflicts: TripAssignmentConflictRecord[],
): string {
  return conflicts.map((c) => c.message).join("\n\n");
}

export function buildOperationalOverridePayload(
  conflicts: TripAssignmentConflictRecord[],
  reason: string,
): TripDispatcherOperationalOverridePayload {
  return {
    reason: reason.trim(),
    conflict_keys: conflicts.map((c) => c.conflict_key),
  };
}

/** When POST /trips succeeded, unwrap partial assignment failure and preserve trip id for retry. */
export function parseTripAssignmentOperationalConflictFromAssignError(
  err: unknown,
): {
  conflict: TripAssignmentOperationalConflictDetail;
  recoveryTrip: { id: number; tripNumber: string | null };
} | null {
  const direct = parseTripAssignmentOperationalConflict(err);
  if (direct) {
    return null;
  }
  if (!isTripAssignmentPartialError(err)) {
    return null;
  }
  const conflict = parseTripAssignmentOperationalConflict(err.assignmentError);
  if (!conflict) {
    return null;
  }
  return {
    conflict,
    recoveryTrip: { id: err.tripId, tripNumber: err.tripNumber },
  };
}

/** Direct PUT assignment failure or stale override revalidation (no new POST /trips). */
export function parseTripAssignmentOperationalConflictForRetry(
  err: unknown,
): TripAssignmentOperationalConflictDetail | null {
  return parseTripAssignmentOperationalConflict(err);
}
