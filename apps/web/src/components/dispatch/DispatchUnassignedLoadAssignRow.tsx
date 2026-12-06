import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Button from "@/components/Button";
import {
  createTripForLoadAssignment,
  getDriverAssignmentHints,
  getTruckAssignmentHints,
  updateTripAssignment,
  type Driver,
  type Trailer,
  type Truck,
} from "@/api";
import {
  formatDispatchHomeAssignTripError,
  isLatestAssignmentHintRequest,
  isTripAssignmentPartialError,
  validateDispatchHomeAssignment,
} from "@/dispatch/dispatchHomeAssignTrip";
import {
  buildOperationalOverridePayload,
  parseTripAssignmentOperationalConflict,
  parseTripAssignmentOperationalConflictForRetry,
  parseTripAssignmentOperationalConflictFromAssignError,
  type TripAssignmentOperationalConflictDetail,
} from "@/dispatch/tripAssignmentOperationalConflict";
import DispatcherOperationalConflictDialog from "@/components/dispatch/DispatcherOperationalConflictDialog";
import type { UnassignedLoadQueueRow } from "@/hooks/useDispatchHomeDashboard";
import { OPS } from "@/routes";

type Props = {
  row: UnassignedLoadQueueRow;
  expanded: boolean;
  onToggleExpand: () => void;
  drivers: Driver[];
  trucks: Truck[];
  trailers: Trailer[];
  onAssigned: () => void;
  /** When false, recovery state is cleared (load no longer in unassigned queue). */
  inUnassignedQueue?: boolean;
  /** "dispatch" renders only the assignment form in the Dispatch screen design and stays on that screen. */
  variant?: "dashboard" | "dispatch";
};

type RecoveryTrip = { id: number; tripNumber: string | null };

export default function DispatchUnassignedLoadAssignRow({
  row,
  expanded,
  onToggleExpand,
  drivers,
  trucks,
  trailers,
  onAssigned,
  inUnassignedQueue = true,
  variant = "dashboard",
}: Props) {
  const navigate = useNavigate();
  const [personId, setPersonId] = useState<number | "">("");
  const [truckId, setTruckId] = useState<number | "">("");
  const [trailerId, setTrailerId] = useState<number | "">("");
  const [warnings, setWarnings] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [recoveryTrip, setRecoveryTrip] = useState<RecoveryTrip | null>(null);
  const [operationalConflict, setOperationalConflict] =
    useState<TripAssignmentOperationalConflictDetail | null>(null);
  const submitLock = useRef(false);
  const hintSeq = useRef(0);

  useEffect(() => {
    if (!expanded) {
      setError(null);
      setSuccess(null);
    }
  }, [expanded]);

  /** Drop recovery when this load row is removed from the unassigned queue (parent unmounts or id churn). */
  useEffect(() => {
    setRecoveryTrip(null);
  }, [row.id]);

  useEffect(() => {
    if (!inUnassignedQueue) {
      setRecoveryTrip(null);
    }
  }, [inUnassignedQueue]);

  const onDriverChange = useCallback(async (value: number | "") => {
    const req = ++hintSeq.current;
    setPersonId(value);
    setError(null);
    if (value === "") {
      setTruckId("");
      setTrailerId("");
      setWarnings([]);
      return;
    }
    try {
      const hints = await getDriverAssignmentHints(value);
      if (!isLatestAssignmentHintRequest(req, hintSeq.current)) return;
      setWarnings(hints.warnings ?? []);
      setTruckId(hints.truck_id ?? "");
      setTrailerId(hints.trailer_id ?? "");
    } catch {
      if (!isLatestAssignmentHintRequest(req, hintSeq.current)) return;
      setWarnings([]);
    }
  }, []);

  const onTruckChange = useCallback(async (value: number | "") => {
    const req = ++hintSeq.current;
    setTruckId(value);
    setError(null);
    if (value === "") {
      setTrailerId("");
      setWarnings([]);
      return;
    }
    try {
      const hints = await getTruckAssignmentHints(value);
      if (!isLatestAssignmentHintRequest(req, hintSeq.current)) return;
      setWarnings(hints.warnings ?? []);
      if (hints.person_id != null) setPersonId(hints.person_id);
      setTrailerId(hints.trailer_id ?? "");
    } catch {
      if (!isLatestAssignmentHintRequest(req, hintSeq.current)) return;
      setWarnings([]);
    }
  }, []);

  const assignmentPayload = () => ({
    person_id: personId === "" ? null : personId,
    truck_id: truckId === "" ? null : truckId,
    trailer_id: trailerId === "" ? null : trailerId,
  });

  const assignAndCreateTrip = async (override?: { reason: string; conflict_keys: string[] }) => {
    if (submitLock.current || busy) return;
    const selection = {
      personId: personId === "" ? null : personId,
      truckId: truckId === "" ? null : truckId,
      trailerId: trailerId === "" ? null : trailerId,
    };
    const validation = validateDispatchHomeAssignment(selection);
    if (validation) {
      setError(validation);
      return;
    }
    submitLock.current = true;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        ...assignmentPayload(),
        ...(override ? { dispatcher_operational_override: override } : {}),
      };
      const trip = recoveryTrip
        ? await updateTripAssignment(recoveryTrip.id, payload)
        : await createTripForLoadAssignment(row.id, payload);
      const label = trip.trip_number?.trim() || `Trip ${trip.id}`;
      setRecoveryTrip(null);
      setOperationalConflict(null);
      if (variant === "dispatch") {
        setSuccess(`Assigned ${label}.`);
        onAssigned();
      } else {
        setSuccess(`Assigned ${label}. Opening trip…`);
        onAssigned();
        navigate(OPS.TRIP_DETAIL(trip.id));
      }
    } catch (e) {
      const partialOperational = parseTripAssignmentOperationalConflictFromAssignError(e);
      if (partialOperational) {
        setRecoveryTrip(partialOperational.recoveryTrip);
        setOperationalConflict(partialOperational.conflict);
        setError(null);
        return;
      }
      const retryConflict = parseTripAssignmentOperationalConflictForRetry(e);
      if (retryConflict) {
        setOperationalConflict(retryConflict);
        setError(null);
        return;
      }
      if (isTripAssignmentPartialError(e)) {
        setRecoveryTrip({ id: e.tripId, tripNumber: e.tripNumber });
        setError(e.message);
      } else {
        setError(formatDispatchHomeAssignTripError(e));
      }
    } finally {
      setBusy(false);
      submitLock.current = false;
    }
  };

  const recoveryLabel =
    recoveryTrip?.tripNumber?.trim() || (recoveryTrip ? `Trip ${recoveryTrip.id}` : null);

  if (variant === "dispatch") {
    return (
      <div data-testid={`unassigned-load-assign-panel-${row.id}`}>
        {recoveryTrip ? (
          <div className="sx-warn" data-testid="dispatch-home-partial-trip-recovery">
            Trip {recoveryLabel} already includes this load. Fix equipment below or{" "}
            <Link to={OPS.TRIP_DETAIL(recoveryTrip.id)} className="link">open the trip</Link>. A new trip will not be created.
          </div>
        ) : null}
        <div className="fm">
          <div>
            <label>Driver</label>
            <select
              value={personId}
              disabled={busy}
              data-testid="dispatch-home-driver-select"
              onChange={(e) => void onDriverChange(e.target.value === "" ? "" : Number(e.target.value))}
            >
              <option value="">Select driver…</option>
              {drivers.map((d) => (
                <option key={d.id} value={d.person_id ?? ""}>
                  {d.first_name} {d.last_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label>Truck</label>
            <select
              value={truckId}
              disabled={busy}
              data-testid="dispatch-home-truck-select"
              onChange={(e) => void onTruckChange(e.target.value === "" ? "" : Number(e.target.value))}
            >
              <option value="">Select truck…</option>
              {trucks.map((t) => (
                <option key={t.id} value={t.id}>{t.unit_number || `Truck #${t.id}`}</option>
              ))}
            </select>
          </div>
          <div>
            <label>Trailer</label>
            <select
              value={trailerId}
              disabled={busy}
              data-testid="dispatch-home-trailer-select"
              onChange={(e) => {
                setTrailerId(e.target.value === "" ? "" : Number(e.target.value));
                setError(null);
              }}
            >
              <option value="">Select trailer…</option>
              {trailers.map((t) => (
                <option key={t.id} value={t.id}>{t.unit_number || `Trailer #${t.id}`}</option>
              ))}
            </select>
          </div>
          <div>
            <button
              type="button"
              className="btn primary"
              disabled={busy}
              onClick={() => void assignAndCreateTrip()}
              data-testid="dispatch-home-assign-create-trip"
            >
              {busy ? "Assigning…" : recoveryTrip ? "Save assignment on trip" : "Assign driver"}
            </button>
          </div>
        </div>
        {warnings.length > 0 ? <div className="sx-warn">{warnings.join(" · ")}</div> : null}
        {error ? <div className="sx-warn" style={{ color: "var(--red)" }} data-testid="dispatch-home-assign-error">{error}</div> : null}
        {success ? <div className="sx-ok">{success}</div> : null}
        <DispatcherOperationalConflictDialog
          open={operationalConflict != null}
          conflicts={operationalConflict?.conflicts ?? []}
          busy={busy}
          onCancel={() => setOperationalConflict(null)}
          onProceed={(reason) => {
            if (!operationalConflict) return;
            void assignAndCreateTrip(buildOperationalOverridePayload(operationalConflict.conflicts, reason));
          }}
        />
      </div>
    );
  }

  return (
    <li className="border-b border-slate-100 last:border-b-0" data-testid={`unassigned-load-row-${row.id}`}>
      <div className="px-2.5 py-1.5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1">
            <div className="truncate text-[12px] font-medium text-slate-900">{row.loadNumber}</div>
            <div className="truncate text-[10px] text-slate-500">Broker ref {row.brokerReference}</div>
            <div className="truncate text-[10px] text-slate-500">
              PU {row.pickupLabel} · {row.origin} → {row.destination}
            </div>
          </div>
          <span className="shrink-0 text-[10px] font-medium text-slate-500">{row.badge}</span>
        </div>
        <div className="mt-1.5 flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-800 hover:bg-slate-50"
            onClick={onToggleExpand}
            data-testid={`unassigned-load-assign-toggle-${row.id}`}
          >
            {expanded
              ? "Hide assignment"
              : recoveryTrip
                ? "Finish trip assignment"
                : "Assign & create trip"}
          </button>
          <Link
            to={row.href}
            className="text-[10px] font-medium text-indigo-700 hover:underline"
          >
            Open load
          </Link>
        </div>
      </div>
      {expanded ? (
        <div
          className="border-t border-slate-100 bg-slate-50/80 px-2.5 py-2"
          data-testid={`unassigned-load-assign-panel-${row.id}`}
        >
          {recoveryTrip ? (
            <p
              className="mb-2 text-[11px] text-amber-900"
              data-testid="dispatch-home-partial-trip-recovery"
            >
              Trip {recoveryLabel} already includes this load. Fix equipment below or{" "}
              <Link to={OPS.TRIP_DETAIL(recoveryTrip.id)} className="font-semibold text-indigo-800 hover:underline">
                open the trip
              </Link>
              . A new trip will not be created.
            </p>
          ) : null}
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <label className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">
              Driver
              <select
                className="mt-0.5 w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[12px] text-slate-900"
                value={personId}
                disabled={busy}
                data-testid="dispatch-home-driver-select"
                onChange={(e) => {
                  const v = e.target.value === "" ? "" : Number(e.target.value);
                  void onDriverChange(v);
                }}
              >
                <option value="">— Select —</option>
                {drivers.map((d) => (
                  <option key={d.id} value={d.person_id ?? ''}>
                    {d.first_name} {d.last_name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">
              Truck
              <select
                className="mt-0.5 w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[12px] text-slate-900"
                value={truckId}
                disabled={busy}
                data-testid="dispatch-home-truck-select"
                onChange={(e) => {
                  const v = e.target.value === "" ? "" : Number(e.target.value);
                  void onTruckChange(v);
                }}
              >
                <option value="">— Select —</option>
                {trucks.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.unit_number || `Truck #${t.id}`}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">
              Trailer
              <select
                className="mt-0.5 w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[12px] text-slate-900"
                value={trailerId}
                disabled={busy}
                data-testid="dispatch-home-trailer-select"
                onChange={(e) => {
                  setTrailerId(e.target.value === "" ? "" : Number(e.target.value));
                  setError(null);
                }}
              >
                <option value="">— Select —</option>
                {trailers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.unit_number || `Trailer #${t.id}`}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {warnings.length > 0 ? (
            <ul className="mt-2 list-disc pl-4 text-[10px] text-amber-800">
              {warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          ) : null}
          {error ? (
            <p className="mt-2 text-[11px] text-red-700" data-testid="dispatch-home-assign-error">
              {error}
            </p>
          ) : null}
          {success ? <p className="mt-2 text-[11px] text-green-800">{success}</p> : null}
          <div className="mt-2 flex flex-wrap gap-2">
            <Button
              type="button"
              disabled={busy}
              onClick={() => void assignAndCreateTrip()}
              data-testid="dispatch-home-assign-create-trip"
            >
              {busy
                ? recoveryTrip
                  ? "Saving assignment…"
                  : "Creating trip…"
                : recoveryTrip
                  ? "Save assignment on trip"
                  : "Assign & Create Trip"}
            </Button>
            {recoveryTrip ? (
              <Link
                to={OPS.TRIP_DETAIL(recoveryTrip.id)}
                className="inline-flex items-center rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-800 hover:bg-slate-50"
                data-testid="dispatch-home-open-partial-trip"
              >
                Open trip
              </Link>
            ) : null}
          </div>
        </div>
      ) : null}
      <DispatcherOperationalConflictDialog
        open={operationalConflict != null}
        conflicts={operationalConflict?.conflicts ?? []}
        busy={busy}
        onCancel={() => setOperationalConflict(null)}
        onProceed={(reason) => {
          if (!operationalConflict) return;
          void assignAndCreateTrip(
            buildOperationalOverridePayload(operationalConflict.conflicts, reason),
          );
        }}
      />
    </li>
  );
}
