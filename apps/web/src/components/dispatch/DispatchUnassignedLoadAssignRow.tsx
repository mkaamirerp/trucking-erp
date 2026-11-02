import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Button from "@/components/Button";
import {
  createTripForLoadAssignment,
  getDriverAssignmentHints,
  getTruckAssignmentHints,
  type Driver,
  type Trailer,
  type Truck,
} from "@/api";
import {
  formatDispatchHomeAssignTripError,
  validateDispatchHomeAssignment,
} from "@/dispatch/dispatchHomeAssignTrip";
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
};

export default function DispatchUnassignedLoadAssignRow({
  row,
  expanded,
  onToggleExpand,
  drivers,
  trucks,
  trailers,
  onAssigned,
}: Props) {
  const navigate = useNavigate();
  const [driverId, setDriverId] = useState<number | "">("");
  const [truckId, setTruckId] = useState<number | "">("");
  const [trailerId, setTrailerId] = useState<number | "">("");
  const [warnings, setWarnings] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const submitLock = useRef(false);

  useEffect(() => {
    if (!expanded) {
      setError(null);
      setSuccess(null);
    }
  }, [expanded]);

  const onDriverChange = useCallback(async (value: number | "") => {
    setDriverId(value);
    setError(null);
    if (value === "") {
      setTruckId("");
      setTrailerId("");
      setWarnings([]);
      return;
    }
    try {
      const hints = await getDriverAssignmentHints(value);
      setWarnings(hints.warnings ?? []);
      setTruckId(hints.truck_id ?? "");
      setTrailerId(hints.trailer_id ?? "");
    } catch {
      setWarnings([]);
    }
  }, []);

  const onTruckChange = useCallback(async (value: number | "") => {
    setTruckId(value);
    setError(null);
    if (value === "") {
      setTrailerId("");
      setWarnings([]);
      return;
    }
    try {
      const hints = await getTruckAssignmentHints(value);
      setWarnings(hints.warnings ?? []);
      if (hints.driver_id != null) setDriverId(hints.driver_id);
      setTrailerId(hints.trailer_id ?? "");
    } catch {
      setWarnings([]);
    }
  }, []);

  const assignAndCreateTrip = async () => {
    if (submitLock.current || busy) return;
    const selection = {
      driverId: driverId === "" ? null : driverId,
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
      const trip = await createTripForLoadAssignment(row.id, {
        driver_id: selection.driverId,
        truck_id: selection.truckId,
        trailer_id: selection.trailerId,
      });
      const label = trip.trip_number?.trim() || `Trip ${trip.id}`;
      setSuccess(`Created ${label}. Opening trip…`);
      onAssigned();
      navigate(OPS.TRIP_DETAIL(trip.id));
    } catch (e) {
      setError(formatDispatchHomeAssignTripError(e));
    } finally {
      setBusy(false);
      submitLock.current = false;
    }
  };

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
            {expanded ? "Hide assignment" : "Assign & create trip"}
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
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <label className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">
              Driver
              <select
                className="mt-0.5 w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[12px] text-slate-900"
                value={driverId}
                disabled={busy}
                data-testid="dispatch-home-driver-select"
                onChange={(e) => {
                  const v = e.target.value === "" ? "" : Number(e.target.value);
                  void onDriverChange(v);
                }}
              >
                <option value="">— Select —</option>
                {drivers.map((d) => (
                  <option key={d.id} value={d.id}>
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
          {error ? <p className="mt-2 text-[11px] text-red-700">{error}</p> : null}
          {success ? <p className="mt-2 text-[11px] text-green-800">{success}</p> : null}
          <div className="mt-2 flex flex-wrap gap-2">
            <Button
              type="button"
              disabled={busy}
              onClick={() => void assignAndCreateTrip()}
              data-testid="dispatch-home-assign-create-trip"
            >
              {busy ? "Creating trip…" : "Assign & Create Trip"}
            </Button>
          </div>
        </div>
      ) : null}
    </li>
  );
}
