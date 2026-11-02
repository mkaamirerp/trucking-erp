import { useCallback, useEffect, useState } from "react";
import {
  createPlannedTrip,
  listDrivers,
  listTrailers,
  listTrucks,
  updateTripAssignment,
  type Driver,
  type Trailer,
  type TripDetail,
  type Truck,
} from "@/api";
import {
  datetimeLocalInputToIso,
  JOB_TYPE_EMPTY_TRAILER,
  JOB_TYPE_TRUCK_REPOSITION,
  JOB_TYPE_YARD_MOVE,
  OPERATIONAL_MOVEMENT_JOB_LABELS,
  OPERATIONAL_MOVEMENT_JOB_TYPES,
  type OperationalMovementJobType,
} from "@/dispatch/operationalMovementTrip";

type Props = {
  open: boolean;
  onClose: () => void;
  onCreated: (trip: TripDetail) => void;
  /** Legacy empty freight shell (add loads on trip page). */
  onCreateEmptyFreightTrip?: () => void;
};

function driverLabel(d: Driver): string {
  return `${d.first_name ?? ""} ${d.last_name ?? ""}`.trim() || `Driver #${d.id}`;
}

export function NewOperationalTripDialog({ open, onClose, onCreated, onCreateEmptyFreightTrip }: Props) {
  const [jobType, setJobType] = useState<OperationalMovementJobType>(JOB_TYPE_EMPTY_TRAILER);
  const [movementOrigin, setMovementOrigin] = useState("");
  const [movementDestination, setMovementDestination] = useState("");
  const [plannedStartLocal, setPlannedStartLocal] = useState("");
  const [driverId, setDriverId] = useState<number | "">("");
  const [truckId, setTruckId] = useState<number | "">("");
  const [trailerId, setTrailerId] = useState<number | "">("");
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [trucks, setTrucks] = useState<Truck[]>([]);
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const onSubmit = useCallback(async () => {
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
    const dId = driverId === "" ? null : driverId;
    const tId = truckId === "" ? null : truckId;
    const rId = trailerId === "" ? null : trailerId;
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
      let trip = await createPlannedTrip({
        job_type: jobType,
        load_ids: [],
        movement_origin: origin,
        movement_destination: dest,
        planned_start_at: plannedIso,
        expected_completion_at: null,
        driver_id: dId,
        truck_id: tId,
        trailer_id: rId,
      });
      trip = await updateTripAssignment(trip.id, {
        driver_id: dId,
        truck_id: tId,
        trailer_id: rId,
      });
      onCreated(trip);
      onClose();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Could not save trip.");
    } finally {
      setBusy(false);
    }
  }, [
    driverId,
    jobType,
    movementDestination,
    movementOrigin,
    onClose,
    onCreated,
    plannedStartLocal,
    trailerId,
    trailerRequiredHint,
    truckId,
  ]);

  if (!open) return null;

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

        <label className="mt-3 block text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
          Movement purpose
        </label>
        <select
          className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-xs"
          value={jobType}
          onChange={(e) => setJobType(e.target.value as OperationalMovementJobType)}
          data-testid="new-trip-job-type"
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
        />

        <div className="mt-3 grid grid-cols-3 gap-2">
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
              Driver
            </label>
            <select
              className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-xs"
              value={driverId}
              onChange={(e) => setDriverId(e.target.value ? Number(e.target.value) : "")}
              data-testid="new-trip-driver"
            >
              <option value="">—</option>
              {drivers.map((d) => (
                <option key={d.id} value={d.id}>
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
          {onCreateEmptyFreightTrip ? (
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
            {busy ? "Saving…" : "Save planned trip"}
          </button>
        </div>
      </div>
    </div>
  );
}
