import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  listDrivers,
  listTrailers,
  listTrucks,
  type Driver,
  type Trailer,
  type TripDetail,
  type Truck,
} from "@/api";
import {
  datetimeLocalInputToIso,
  isOperationalTripAssignmentPartialError,
  JOB_TYPE_EMPTY_TRAILER,
  JOB_TYPE_TRUCK_REPOSITION,
  JOB_TYPE_YARD_MOVE,
  OPERATIONAL_MOVEMENT_JOB_LABELS,
  OPERATIONAL_MOVEMENT_JOB_TYPES,
  retryOperationalTripAssignment,
  saveOperationalTripWithAssignment,
  type OperationalMovementJobType,
} from "@/dispatch/operationalMovementTrip";
import { OPS } from "@/routes";

type Props = {
  open: boolean;
  onClose: () => void;
  onCreated: (trip: TripDetail) => void;
  /** Legacy empty freight shell (add loads on trip page). */
  onCreateEmptyFreightTrip?: () => void;
};

type RecoveryTrip = { id: number; tripNumber: string | null };

function driverLabel(d: Driver): string {
  return `${d.first_name ?? ""} ${d.last_name ?? ""}`.trim() || `Driver #${d.id}`;
}

export function NewOperationalTripDialog({ open, onClose, onCreated, onCreateEmptyFreightTrip }: Props) {
  const [jobType, setJobType] = useState<OperationalMovementJobType>(JOB_TYPE_EMPTY_TRAILER);
  const [movementOrigin, setMovementOrigin] = useState("");
  const [movementDestination, setMovementDestination] = useState("");
  const [plannedStartLocal, setPlannedStartLocal] = useState("");
  const [personId, setPersonId] = useState<number | "">("");
  const [truckId, setTruckId] = useState<number | "">("");
  const [trailerId, setTrailerId] = useState<number | "">("");
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [trucks, setTrucks] = useState<Truck[]>([]);
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recoveryTrip, setRecoveryTrip] = useState<RecoveryTrip | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    void (async () => {
      try {
        const [dr, tk, tr] = await Promise.all([listDrivers(), listTrucks(), listTrailers()]);
        setDrivers(dr);
        setTrucks(tk.items ?? []);
        setTrailers(tr.items ?? []);
      } catch {
        setError("Could not load drivers or equipment.");
      }
    })();
  }, [open]);

  const trailerRequiredHint = jobType === JOB_TYPE_EMPTY_TRAILER || jobType === JOB_TYPE_YARD_MOVE;

  const assignmentPayload = useCallback(() => {
    const dId = personId === "" ? null : personId;
    const tId = truckId === "" ? null : truckId;
    const rId = trailerId === "" ? null : trailerId;
    return { dId, tId, rId };
  }, [personId, trailerId, truckId]);

  const onSubmit = useCallback(async () => {
    if (recoveryTrip) {
      const { dId, tId, rId } = assignmentPayload();
      if (dId == null || tId == null) {
        setError("Select a driver and truck.");
        return;
      }
      if (trailerRequiredHint && rId == null) {
        setError("Select a trailer for this movement type.");
        return;
      }
      setBusy(true);
      setError(null);
      try {
        const trip = await retryOperationalTripAssignment(recoveryTrip.id, {
          person_id: dId,
          truck_id: tId,
          trailer_id: rId,
        });
        setRecoveryTrip(null);
        onCreated(trip);
        onClose();
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Could not save assignment.");
      } finally {
        setBusy(false);
      }
      return;
    }

    const origin = movementOrigin.trim();
    const dest = movementDestination.trim();
    if (!origin || !dest) {
      setError("Enter origin and destination.");
      return;
    }
    const plannedIso = datetimeLocalInputToIso(plannedStartLocal);
    if (!plannedIso) {
      setError("Choose a planned date and time.");
      return;
    }
    const { dId, tId, rId } = assignmentPayload();
    if (dId == null || tId == null) {
      setError("Select a driver and truck.");
      return;
    }
    if (trailerRequiredHint && rId == null) {
      setError("Select a trailer for this movement type.");
      return;
    }

    setBusy(true);
    setError(null);
    try {
      const trip = await saveOperationalTripWithAssignment({
        job_type: jobType,
        movement_origin: origin,
        movement_destination: dest,
        planned_start_at: plannedIso,
        person_id: dId,
        truck_id: tId,
        trailer_id: rId,
      });
      setRecoveryTrip(null);
      onCreated(trip);
      onClose();
    } catch (e: unknown) {
      if (isOperationalTripAssignmentPartialError(e)) {
        setRecoveryTrip({ id: e.tripId, tripNumber: e.tripNumber });
        setError(e.message);
      } else {
        setError(e instanceof Error ? e.message : "Could not save trip.");
      }
    } finally {
      setBusy(false);
    }
  }, [
    assignmentPayload,
    jobType,
    movementDestination,
    movementOrigin,
    onClose,
    onCreated,
    plannedStartLocal,
    recoveryTrip,
    trailerRequiredHint,
  ]);

  if (!open) return null;

  const recoveryLabel = recoveryTrip?.tripNumber?.trim() || (recoveryTrip ? `#${recoveryTrip.id}` : "");

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-operational-trip-title"
      data-testid="new-operational-trip-dialog"
    >
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] p-4 shadow-lg">
        <h2 id="new-operational-trip-title" className="text-sm font-semibold text-[var(--trk-heading)]">
          New trip — equipment movement
        </h2>
        <p className="mt-1 text-[11px] text-[var(--trk-text-muted)]">
          Create a numbered trip without a commercial load. Assignment uses the same trip rules as freight dispatch.
        </p>

        {recoveryTrip ? (
          <div
            className="mt-3 rounded border border-amber-600/40 bg-amber-50/80 px-3 py-2 text-[11px] text-amber-950"
            data-testid="new-trip-recovery-panel"
          >
            <p className="font-semibold">Trip {recoveryLabel} was created — assignment still needs saving.</p>
            <p className="mt-1">Do not create another trip. Retry assignment or open the trip to finish there.</p>
            <Link
              to={OPS.TRIP_DETAIL(recoveryTrip.id)}
              className="mt-2 inline-block font-semibold text-[var(--trk-accent)] underline"
              data-testid="new-trip-open-trip"
              onClick={() => onClose()}
            >
              Open trip
            </Link>
          </div>
        ) : null}

        <label className="mt-3 block text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
          Movement purpose
        </label>
        <select
          className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-xs"
          value={jobType}
          onChange={(e) => setJobType(e.target.value as OperationalMovementJobType)}
          data-testid="new-trip-job-type"
          disabled={recoveryTrip != null}
        >
          {OPERATIONAL_MOVEMENT_JOB_TYPES.map((jt) => (
            <option key={jt} value={jt}>
              {OPERATIONAL_MOVEMENT_JOB_LABELS[jt]}
            </option>
          ))}
        </select>

        <div className="mt-3 grid grid-cols-2 gap-2">
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
              Origin
            </label>
            <input
              className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-xs"
              value={movementOrigin}
              onChange={(e) => setMovementOrigin(e.target.value)}
              placeholder="City, yard, terminal…"
              data-testid="new-trip-origin"
              readOnly={recoveryTrip != null}
            />
          </div>
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
              Destination
            </label>
            <input
              className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-xs"
              value={movementDestination}
              onChange={(e) => setMovementDestination(e.target.value)}
              placeholder="City, yard, terminal…"
              data-testid="new-trip-destination"
              readOnly={recoveryTrip != null}
            />
          </div>
        </div>

        <label className="mt-3 block text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
          Planned start
        </label>
        <input
          type="datetime-local"
          className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-xs"
          value={plannedStartLocal}
          onChange={(e) => setPlannedStartLocal(e.target.value)}
          data-testid="new-trip-planned-start"
          readOnly={recoveryTrip != null}
        />

        <div className="mt-3 grid grid-cols-3 gap-2">
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
              Driver
            </label>
            <select
              className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-xs"
              value={personId}
              onChange={(e) => setPersonId(e.target.value ? Number(e.target.value) : "")}
              data-testid="new-trip-driver"
            >
              <option value="">—</option>
              {drivers.map((d) => (
                <option key={d.id} value={d.person_id ?? ''}>
                  {driverLabel(d)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
              Truck
            </label>
            <select
              className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-xs"
              value={truckId}
              onChange={(e) => setTruckId(e.target.value ? Number(e.target.value) : "")}
              data-testid="new-trip-truck"
            >
              <option value="">—</option>
              {trucks.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.unit_number}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
              Trailer{trailerRequiredHint ? " *" : ""}
            </label>
            <select
              className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-xs"
              value={trailerId}
              onChange={(e) => setTrailerId(e.target.value ? Number(e.target.value) : "")}
              data-testid="new-trip-trailer"
            >
              <option value="">—</option>
              {trailers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.unit_number}
                </option>
              ))}
            </select>
          </div>
        </div>

        {jobType === JOB_TYPE_TRUCK_REPOSITION ? (
          <p className="mt-2 text-[10px] text-[var(--trk-text-muted)]">Trailer optional for truck reposition.</p>
        ) : null}

        {error ? <p className="mt-3 text-[11px] text-red-700">{error}</p> : null}

        <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
          {onCreateEmptyFreightTrip && !recoveryTrip ? (
            <button
              type="button"
              className="mr-auto text-[10px] text-[var(--trk-accent)] underline"
              onClick={() => {
                onClose();
                onCreateEmptyFreightTrip();
              }}
            >
              Empty freight trip (add loads later)
            </button>
          ) : null}
          <button
            type="button"
            className="rounded border border-[var(--trk-border)] px-3 py-1 text-[11px] font-semibold"
            onClick={onClose}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            type="button"
            className="rounded border border-[var(--trk-heading)]/50 bg-[var(--trk-heading)]/15 px-3 py-1 text-[11px] font-semibold text-[var(--trk-heading)] disabled:opacity-45"
            disabled={busy}
            onClick={() => void onSubmit()}
            data-testid="new-trip-save"
          >
            {busy ? "Saving…" : recoveryTrip ? "Retry assignment" : "Save planned trip"}
          </button>
        </div>
      </div>
    </div>
  );
}
