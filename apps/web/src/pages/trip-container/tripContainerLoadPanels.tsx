/**
 * Shared Trip Container load / assignment panels (legacy + v31).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { clsx } from "clsx";
import {
  addLoadToTrip,
  completeTrip,
  getDriverAssignmentHints,
  getTruckAssignmentHints,
  listDrivers,
  listLoads,
  listTrailers,
  listTrucks,
  removeLoadFromTrip,
  updateTripAssignment,
  type Driver,
  type Load,
  type LoadStop,
  type Trailer,
  type TripDetail,
  type TripMemberLoad,
  type Truck,
} from "@/api";
import { OPS } from "@/routes";
import { formatRouteFromStops, sortedStops, formatStopCityState } from "@/utils/loadStops";
import StopExecutionActions from "./StopExecutionActions";
import LoadPodEvidencePanel from "./LoadPodEvidencePanel";
import { formatMovementRouteSummary, OPERATIONAL_TRIP_EXECUTION_NOTE } from "@/dispatch/operationalMovementTrip";
import { canCompleteTrip } from "./custodyOperator";

function formatMoney(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 2 }).format(n);
}

export function OperationalTripCloseoutPanel({
  trip,
  onRefresh,
  btnPrimary,
}: {
  trip: TripDetail;
  onRefresh: () => Promise<void>;
  btnPrimary: string;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const route = formatMovementRouteSummary(trip.movement_origin, trip.movement_destination);
  const completeEnabled = canCompleteTrip(trip) && !pending;

  return (
    <div className="mt-2 space-y-2 rounded border border-[var(--trk-border)] bg-[var(--trk-bg)]/40 px-2 py-2" data-testid="operational-trip-closeout">
      {route ? (
        <p className="text-[10px] text-[var(--trk-text)]">
          Route: <span className="font-medium">{route}</span>
        </p>
      ) : null}
      <p className="text-[9px] leading-snug text-[var(--trk-text-muted)]">{OPERATIONAL_TRIP_EXECUTION_NOTE}</p>
      {(trip.status || "").toLowerCase() === "completed" ? (
        <p className="text-[10px] font-medium text-[var(--trk-text-muted)]">Movement completed.</p>
      ) : (
        <button
          type="button"
          className={btnPrimary}
          data-testid="operational-complete-trip"
          disabled={!completeEnabled}
          onClick={() => {
            if (!completeEnabled) return;
            void (async () => {
              setPending(true);
              setError(null);
              try {
                await completeTrip(trip.id);
                await onRefresh();
              } catch (e: unknown) {
                setError(e instanceof Error ? e.message : "Complete failed");
              } finally {
                setPending(false);
              }
            })();
          }}
        >
          {pending ? "Completing…" : "Complete Trip"}
        </button>
      )}
      {error ? (
        <p className="text-[10px] text-[var(--trk-danger)]" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function applySecondaryFilters(
  items: TripListItem[],
  opts: { driver: string; truck: string; trailer: string; todayOnly: boolean },
): TripListItem[] {
  let out = items;
  const dQ = opts.driver.trim().toLowerCase();
  const tQ = opts.truck.trim().toLowerCase();
  const rQ = opts.trailer.trim().toLowerCase();
  if (dQ) {
    out = out.filter((t) => {
      const name = t.driver ? `${t.driver.first_name} ${t.driver.last_name}`.toLowerCase() : "";
      return name.includes(dQ) || String(t.person_id ?? "").includes(dQ);
    });
  }
  if (tQ) {
    out = out.filter((t) => (t.truck?.unit_number ?? "").toLowerCase().includes(tQ) || String(t.truck_id ?? "").includes(tQ));
  }
  if (rQ) {
    out = out.filter(
      (t) => (t.trailer?.unit_number ?? "").toLowerCase().includes(rQ) || String(t.trailer_id ?? "").includes(rQ),
    );
  }
  if (opts.todayOnly) {
    const day = new Date().toDateString();
    out = out.filter((t) => {
      const u = t.updated_at ? new Date(t.updated_at).toDateString() : "";
      return u === day;
    });
  }
  return out;
}

export function docsIndicator(load: Load | null): { label: string; warn: boolean } {
  if (!load) return { label: "Docs ···", warn: false };
  if (load.review_required) return { label: "Review ⚠", warn: true };
  if (load.document_snapshot_confirmed_at) return { label: "Docs ✓", warn: false };
  return { label: "Docs ⚠", warn: true };
}

function LoadFutureOpsBar() {
  const chip =
    "rounded border border-dashed border-[var(--trk-border)] px-1.5 py-0.5 text-[9px] text-[var(--trk-text-muted)] opacity-80";
  return (
    <div className="mt-2 border-t border-[var(--trk-border)]/60 pt-2">
      <div className="mb-1 text-[9px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
        Future operations · ·· soon
      </div>
      <div className="flex flex-wrap gap-1">
        <span className={chip}>Custody / Terminal</span>
        <span className={chip}>Handoff</span>
        <span className={chip}>Trailer transfer</span>
        <span className={chip}>Continuity across trips</span>
      </div>
    </div>
  );
}

function StopRow({
  loadId,
  stop,
  idx,
  open,
  stopKey,
  onToggle,
  tripId,
  tripStatus,
  membershipStatus,
  onStopsChanged,
}: {
  loadId: number;
  stop: LoadStop;
  idx: number;
  open: boolean;
  stopKey: string;
  onToggle: () => void;
  tripId?: number;
  tripStatus?: string;
  membershipStatus?: string;
  onStopsChanged?: () => Promise<void>;
}) {
  const appt = [stop.appointment_date, stop.appointment_time_text].filter(Boolean).join(" · ");
  return (
    <li className="rounded border border-[var(--trk-border)]/80 bg-[var(--trk-surface)]">
      <div
        className="flex min-h-[30px] cursor-pointer flex-wrap items-center gap-2 px-2 py-0.5 text-[10px]"
        onClick={onToggle}
      >
        <span className="text-[var(--trk-text-muted)]">{open ? "▼" : "▶"}</span>
        <span className="tabular-nums text-[var(--trk-text-muted)]">{(stop.sequence ?? idx) + 1}</span>
        <span className="font-medium">{stop.stop_type}</span>
        <span>{stop.facility_name ?? "—"}</span>
        <span className="text-[var(--trk-text-muted)]">{formatStopCityState(stop)}</span>
        <span className="text-[var(--trk-text-muted)]">{appt || "—"}</span>
        <span className="text-[var(--trk-text-muted)]">{stop.reference_number ?? "—"}</span>
        <span className="ml-auto rounded border border-dashed border-[var(--trk-border)] px-1 text-[9px] text-[var(--trk-text-muted)]">
          Status ···
        </span>
      </div>
      {open ? (
        <div className="border-t border-[var(--trk-border)] px-3 py-1 text-[9px] text-[var(--trk-text-muted)]">
          {[stop.street, stop.city, stop.state_or_province, stop.postal_code, stop.country].filter(Boolean).join(", ") ||
            "—"}
          {stop.appointment_type ? ` · ${stop.appointment_type}` : ""}
          {stop.scheduled_at ? <div className="mt-0.5">Scheduled: {stop.scheduled_at}</div> : null}
          {stop.arrived_at ? <div className="mt-0.5">Arrived: {stop.arrived_at}</div> : null}
          {stop.unloading_started_at ? <div className="mt-0.5">Unloading started: {stop.unloading_started_at}</div> : null}
          {stop.unloading_completed_at ? <div className="mt-0.5">Unloading completed: {stop.unloading_completed_at}</div> : null}
          {stop.departed_at ? <div className="mt-0.5">Departed: {stop.departed_at}</div> : null}
          {stop.notes ? <div className="mt-1 italic">{stop.notes}</div> : null}
          {stop.commodity_notes ? <div className="mt-0.5">Commodity notes: {stop.commodity_notes}</div> : null}
          {stop.reference_number ? <div className="mt-0.5">Ref: {stop.reference_number}</div> : null}
          {tripId != null && tripStatus && membershipStatus && onStopsChanged ? (
            <StopExecutionActions
              tripId={tripId}
              loadId={loadId}
              tripStatus={tripStatus}
              membershipStatus={membershipStatus}
              stop={stop}
              onRecorded={onStopsChanged}
            />
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

function ExpandedLoadSummary({
  load,
  onToggleStop,
  expandedStops,
  tripId,
  tripStatus,
  membershipStatus,
  onStopsChanged,
}: {
  load: Load;
  onToggleStop: (loadId: number, stopKey: string) => void;
  expandedStops: Set<string>;
  tripId: number;
  tripStatus: string;
  membershipStatus: string;
  onStopsChanged: () => Promise<void>;
}) {
  const location = useLocation();
  const loadLinkState = { returnTo: location.pathname + location.search };
  const stops = sortedStops(load.stops);
  const docSnap = load.document_snapshot_confirmed_at
    ? `Snapshot confirmed ${new Date(load.document_snapshot_confirmed_at).toLocaleString()}`
    : "Document snapshot not confirmed";
  return (
    <div className="space-y-2 text-[10px]">
      {load.review_required ? (
        <div className="rounded border border-[var(--trk-warning)] bg-[var(--trk-surface-2)] px-2 py-1 text-[10px] text-[var(--trk-text)]">
          <span className="font-semibold text-[var(--trk-warning)]">Review: </span>
          Required before dispatch documents.
        </div>
      ) : null}
      {load.is_duplicate_of_load_id != null ? (
        <div className="rounded border border-[var(--trk-warning)] bg-[var(--trk-surface-2)] px-2 py-1 text-[10px] text-[var(--trk-text)]">
          <span className="font-semibold text-[var(--trk-warning)]">Duplicate: </span>
          Possible duplicate of load #{load.is_duplicate_of_load_id}
        </div>
      ) : null}
      <div className="grid gap-1 sm:grid-cols-2 text-[var(--trk-text-muted)]">
        <div>Broker: {load.broker_name_snapshot || load.broker?.name || "—"}</div>
        <div>Contact: {load.broker_contact_name_snapshot || load.broker_contact?.name || "—"}</div>
        <div>Ref: {load.broker_load_reference ?? "—"}</div>
        <div>Load #: {load.load_number ?? "—"}</div>
        <div>Commodity: {load.commodity ?? "—"}</div>
        <div>Equipment: {load.equipment_type ?? "—"}</div>
        <div>Weight: {load.estimated_weight != null ? `${load.estimated_weight} lb` : "—"}</div>
        <div>
          Rate: {formatMoney(load.rate)} / customer {formatMoney(load.customer_rate)}
        </div>
      </div>
      <div className="text-[9px] text-[var(--trk-text-muted)]">{docSnap}</div>
      <LoadPodEvidencePanel loadId={load.id} />
      {load.internal_notes?.trim() ? (
        <div className="text-[var(--trk-text-muted)]">
          <span className="font-semibold text-[var(--trk-text)]">Notes: </span>
          {load.internal_notes.trim().slice(0, 200)}
          {load.internal_notes.length > 200 ? "…" : ""}
        </div>
      ) : null}
      <div>
        <div className="mb-0.5 text-[9px] font-semibold uppercase text-[var(--trk-text-muted)]">Stops</div>
        <ul className="space-y-0.5">
          {stops.map((s, idx) => {
            const sk = `${s.id ?? idx}-${idx}`;
            const open = expandedStops.has(`${load.id}:${sk}`);
            return (
              <StopRow
                key={sk}
                loadId={load.id}
                stop={s}
                idx={idx}
                open={open}
                stopKey={sk}
                onToggle={() => onToggleStop(load.id, sk)}
                tripId={tripId}
                tripStatus={tripStatus}
                membershipStatus={membershipStatus}
                onStopsChanged={onStopsChanged}
              />
            );
          })}
        </ul>
      </div>
      <LoadFutureOpsBar />
      <Link
        to={OPS.LOAD_DETAIL(load.id)}
        state={loadLinkState}
        className="inline-block rounded border border-[var(--trk-heading)]/40 px-2 py-0.5 text-[10px] font-semibold text-[var(--trk-heading)]"
      >
        Open full Load Workspace
      </Link>
    </div>
  );
}

export function SlimAssignmentPanel({
  tripId,
  detail,
  assignOk,
  onRefreshTripDetail,
  onRefreshList,
  btnPrimary,
}: {
  tripId: number;
  detail: TripDetail;
  assignOk: boolean;
  onRefreshTripDetail: (id: number) => void;
  onRefreshList: () => void;
  btnPrimary: string;
}) {
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [trucks, setTrucks] = useState<Truck[]>([]);
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [pickBusy, setPickBusy] = useState(false);
  const [draftD, setDraftD] = useState(String(detail.person_id ?? ""));
  const [draftT, setDraftT] = useState(String(detail.truck_id ?? ""));
  const [draftR, setDraftR] = useState(String(detail.trailer_id ?? ""));
  const [saveBusy, setSaveBusy] = useState(false);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const hintSeq = useRef(0);
  const [equipmentHint, setEquipmentHint] = useState<string | null>(null);

  const chooseDriver = (value: string) => {
    const req = ++hintSeq.current;
    setDraftD(value);
    setDraftT("");
    setDraftR("");
    setEquipmentHint(null);
    if (!value) return;
    void getDriverAssignmentHints(Number(value)).then((hint) => {
      if (req !== hintSeq.current) return;
      if (hint.truck_id != null) setDraftT((v) => v || String(hint.truck_id));
      if (hint.truck_source === "current" && hint.trailer_id != null) setDraftR((v) => v || String(hint.trailer_id));
      setEquipmentHint(
        hint.warnings?.length ? `Equipment review: ${hint.warnings.join(", ")}` :
        hint.truck_source === "current" ? "Confirmed equipment suggested (editable)." :
        hint.truck_source === "default" ? "Default truck only; physical trailer unconfirmed." :
        "No confirmed equipment; select manually and confirm when in use."
      );
    }).catch(() => {
      if (req === hintSeq.current) setEquipmentHint("Equipment suggestions unavailable; select manually.");
    });
  };
  const chooseTruck = (value: string) => {
    const req = ++hintSeq.current;
    setDraftT(value);
    setDraftR("");
    setEquipmentHint(null);
    if (!value) return;
    void getTruckAssignmentHints(Number(value)).then((hint) => {
      if (req !== hintSeq.current) return;
      if (hint.person_id != null) setDraftD((v) => v || String(hint.person_id));
      if (hint.trailer_id != null) setDraftR((v) => v || String(hint.trailer_id));
      setEquipmentHint(hint.warnings?.length ? `Equipment review: ${hint.warnings.join(", ")}` :
        hint.driver_source === "current" || hint.trailer_source === "hooked"
        ? "Confirmed equipment suggested (editable)." : "No confirmed equipment; select manually.");
    }).catch(() => {
      if (req === hintSeq.current) setEquipmentHint("Equipment suggestions unavailable; select manually.");
    });
  };

  useEffect(() => {
    setDraftD(String(detail.person_id ?? ""));
    setDraftT(String(detail.truck_id ?? ""));
    setDraftR(String(detail.trailer_id ?? ""));
    hintSeq.current += 1;
    setEquipmentHint(null);
  }, [detail.person_id, detail.truck_id, detail.trailer_id, detail.id]);

  useEffect(() => {
    if (!assignOk) return;
    let c = false;
    void (async () => {
      setPickBusy(true);
      try {
        const [dRes, tRes, rRes] = await Promise.all([
          listDrivers({ limit: 200 }),
          listTrucks({ page: 1, size: 200 }),
          listTrailers({ page: 1, size: 200 }),
        ]);
        if (!c) {
          setDrivers(dRes);
          setTrucks(tRes.items);
          setTrailers(rRes.items);
        }
      } finally {
        if (!c) setPickBusy(false);
      }
    })();
    return () => {
      c = true;
    };
  }, [assignOk, tripId]);

  if (!assignOk) {
    return <p className="text-[9px] text-[var(--trk-text-muted)]">Assignment locked for this trip status.</p>;
  }

  const saveAssignment = async () => {
    setSaveBusy(true);
    setActionErr(null);
    try {
      const person_id = draftD.trim() === "" ? null : Number(draftD);
      const truck_id = draftT.trim() === "" ? null : Number(draftT);
      const trailer_id = draftR.trim() === "" ? null : Number(draftR);
      await updateTripAssignment(tripId, { person_id, truck_id, trailer_id });
      onRefreshTripDetail(tripId);
      onRefreshList();
    } catch (e: unknown) {
      setActionErr(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaveBusy(false);
    }
  };

  return (
    <div className="space-y-2 border-t border-[var(--trk-border)]/60 pt-2">
      {pickBusy ? <p className="text-[9px] text-[var(--trk-text-muted)]">Loading pickers…</p> : null}
      <div className="grid gap-1 sm:grid-cols-3">
        <select
          value={draftD}
          onChange={(e) => chooseDriver(e.target.value)}
          className="rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] px-1 py-0.5 text-[10px]"
        >
          <option value="">— Driver —</option>
          {drivers.map((d) => (
            <option key={d.id} value={String(d.person_id ?? '')}>
              {d.first_name} {d.last_name}
            </option>
          ))}
        </select>
        <select
          value={draftT}
          onChange={(e) => chooseTruck(e.target.value)}
          className="rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] px-1 py-0.5 text-[10px]"
        >
          <option value="">— Truck —</option>
          {trucks.map((t) => (
            <option key={t.id} value={String(t.id)}>
              {t.unit_number}
            </option>
          ))}
        </select>
        <select
          value={draftR}
          onChange={(e) => {
            hintSeq.current += 1;
            setDraftR(e.target.value);
          }}
          className="rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] px-1 py-0.5 text-[10px]"
        >
          <option value="">— Trailer —</option>
          {trailers.map((r) => (
            <option key={r.id} value={String(r.id)}>
              {r.unit_number}
            </option>
          ))}
        </select>
      </div>
      {equipmentHint ? <p role="status" className="text-[9px] text-[var(--trk-text-muted)]">{equipmentHint}</p> : null}
      <button type="button" className={btnPrimary} disabled={saveBusy} onClick={() => void saveAssignment()}>
        {saveBusy ? "…" : "Update assignment"}
      </button>
      {actionErr ? <p className="text-[9px] text-[var(--trk-danger)]">{actionErr}</p> : null}
    </div>
  );
}

export function AddLoadPanel({
  tripId,
  memOpen,
  onRefreshTripDetail,
  onRefreshList,
  btn,
  btnPrimary,
}: {
  tripId: number;
  memOpen: boolean;
  onRefreshTripDetail: (id: number) => void;
  onRefreshList: () => void;
  btn: string;
  btnPrimary: string;
}) {
  const [addId, setAddId] = useState("");
  const [addBusy, setAddBusy] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchRes, setSearchRes] = useState<Load[]>([]);
  const [searchBusy, setSearchBusy] = useState(false);

  const runSearch = async () => {
    const q = searchQ.trim();
    if (!q) return;
    setSearchBusy(true);
    try {
      const p = await listLoads({ search: q, page: 1, size: 15 });
      setSearchRes(p.items);
    } finally {
      setSearchBusy(false);
    }
  };

  if (!memOpen) {
    return <p className="text-[9px] text-[var(--trk-text-muted)]">Add load is only available while trip is planned (not cancelled).</p>;
  }

  return (
    <div className="space-y-2 border-t border-[var(--trk-border)]/60 pt-2">
      <div className="flex flex-wrap gap-1">
        <input
          value={searchQ}
          onChange={(e) => setSearchQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void runSearch()}
          placeholder="Search loads…"
          className="min-w-[140px] flex-1 rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] px-1 py-0.5 text-[10px]"
        />
        <button type="button" className={btn} disabled={searchBusy} onClick={() => void runSearch()}>
          Search
        </button>
      </div>
      {searchRes.length > 0 ? (
        <ul className="max-h-32 overflow-y-auto text-[10px]">
          {searchRes.map((row) => (
            <li key={row.id} className="flex justify-between gap-1 border-b border-[var(--trk-border)]/50 py-0.5">
              <span>
                #{row.load_number} · {row.broker_name_snapshot ?? "—"}
              </span>
              <button
                type="button"
                className={btnPrimary}
                disabled={addBusy}
                onClick={async () => {
                  setAddBusy(true);
                  try {
                    await addLoadToTrip(tripId, { load_id: row.id });
                    setSearchRes([]);
                    setSearchQ("");
                    onRefreshTripDetail(tripId);
                    onRefreshList();
                  } catch (e: unknown) {
                    alert(e instanceof Error ? e.message : "Add failed");
                  } finally {
                    setAddBusy(false);
                  }
                }}
              >
                Add
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      <div className="flex flex-wrap items-center gap-1">
        <input
          value={addId}
          onChange={(e) => setAddId(e.target.value)}
          placeholder="Load ID"
          className="w-24 rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] px-1 py-0.5 text-[10px]"
        />
        <button
          type="button"
          className={btnPrimary}
          disabled={addBusy}
          onClick={async () => {
            const id = Number(addId.trim());
            if (!Number.isFinite(id) || id < 1) return;
            setAddBusy(true);
            try {
              await addLoadToTrip(tripId, { load_id: id });
              setAddId("");
              onRefreshTripDetail(tripId);
              onRefreshList();
            } catch (e: unknown) {
              alert(e instanceof Error ? e.message : "Add failed");
            } finally {
              setAddBusy(false);
            }
          }}
        >
          + Add by ID
        </button>
      </div>
    </div>
  );
}

function DriverRoutePlaceholder() {
  return (
    <div className="rounded border border-dashed border-[var(--trk-border)] bg-[var(--trk-bg)]/30 px-3 py-4 text-center text-[11px] text-[var(--trk-text-muted)]">
      Driver Route View will merge stops across loads when a trip-level itinerary API is available.
      <br />
      <span className="text-[10px]">Expand load blocks and open Dispatch View to work loads today.</span>
    </div>
  );
}

function buildMergedStopRows(
  members: TripMemberLoad[],
  loadById: Map<number, Load>,
): { loadNum: string; loadId: number; stop: LoadStop; key: string }[] {
  const rows: { loadNum: string; loadId: number; stop: LoadStop; key: string }[] = [];
  for (const m of members) {
    const load = loadById.get(m.load_id);
    if (!load?.stops?.length) continue;
    let i = 0;
    for (const s of sortedStops(load.stops)) {
      rows.push({
        loadNum: m.load_number ?? load.load_number ?? String(m.load_id),
        loadId: m.load_id,
        stop: s,
        key: `${m.load_id}-${String(s.id ?? i)}-${i}`,
      });
      i++;
    }
  }
  return rows;
}

function stopKindBadgeClass(stopType: string | undefined): string {
  const u = (stopType || "").toUpperCase();
  if (u === "PICKUP") return "border-[var(--trk-success)] bg-[var(--trk-success)]/15 text-[var(--trk-success)]";
  if (u === "DELIVERY" || u === "DROP") return "border-[var(--trk-accent)] bg-[var(--trk-accent)]/12 text-[var(--trk-accent)]";
  return "border-[var(--trk-border-strong)] bg-[var(--trk-surface-2)] text-[var(--trk-text-muted)]";
}

function TripMergedStopsTimeline({
  members,
  loadById,
  title = "Trip route",
}: {
  members: TripMemberLoad[];
  loadById: Map<number, Load>;
  title?: string;
}) {
  const rows = buildMergedStopRows(members, loadById);
  const missing = members.some((m) => {
    const lo = loadById.get(m.load_id);
    return !lo?.stops?.length;
  });
  const cap = 28;
  const slice = rows.slice(0, cap);

  if (rows.length === 0) {
    return (
      <div className="mb-3 rounded-lg border border-dashed border-[var(--trk-border)] bg-[var(--trk-surface)]/80 px-3 py-2.5">
        {missing ? (
          <p className="text-[10px] leading-snug text-[var(--trk-warning)]">
            Partial route — expand member loads below to fetch stops for a merged timeline.
          </p>
        ) : (
          <p className="text-[10px] text-[var(--trk-text-muted)]">No stops on active loads yet.</p>
        )}
      </div>
    );
  }

  return (
    <div className="mb-3 rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-2.5 py-2 shadow-sm">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--trk-border)] pb-1.5">
        <span className="text-[9px] font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">{title}</span>
        <span className="font-mono text-[10px] font-semibold text-[var(--trk-text)]">{rows.length} stops</span>
      </div>
      {missing ? (
        <p className="mb-2 text-[9px] text-[var(--trk-warning)]">Showing loaded loads only — expand others for full sequence.</p>
      ) : null}
      <ol className="space-y-0">
        {slice.map((r, idx) => {
          const appt = [r.stop.appointment_date, r.stop.appointment_time_text].filter(Boolean).join(" · ");
          const isLast = idx === slice.length - 1;
          const u = (r.stop.stop_type || "").toUpperCase();
          const docsPending = u === "DELIVERY" || u === "DROP";
          const loadForStop = loadById.get(r.loadId) ?? null;
          return (
            <li key={r.key} className="flex gap-2">
              <div className="flex w-4 shrink-0 flex-col items-center pt-0.5">
                <span
                  className={clsx(
                    "h-2.5 w-2.5 shrink-0 rounded-full border-2",
                    u === "PICKUP"
                      ? "border-[var(--trk-success)] bg-[var(--trk-success)]/30"
                      : u === "DELIVERY" || u === "DROP"
                        ? "border-[var(--trk-accent)] bg-[var(--trk-accent)]/25"
                        : "border-[var(--trk-border-strong)] bg-[var(--trk-surface)]",
                  )}
                  aria-hidden
                />
                {!isLast ? <span className="my-0.5 w-px flex-1 min-h-[12px] bg-[var(--trk-border-strong)]" aria-hidden /> : null}
              </div>
              <div className={clsx("min-w-0 flex-1 pb-3", isLast && "pb-0")}>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span
                    className={clsx(
                      "rounded border px-1 py-0 text-[8px] font-bold uppercase tracking-wide",
                      stopKindBadgeClass(r.stop.stop_type),
                    )}
                  >
                    {r.stop.stop_type || "STOP"}
                  </span>
                  <span className="text-[10px] font-semibold text-[var(--trk-text)]">{r.stop.facility_name ?? "—"}</span>
                  <span className="text-[9px] text-[var(--trk-text-muted)]">{formatStopCityState(r.stop)}</span>
                </div>
                <div className="mt-0.5 text-[9px] text-[var(--trk-text-muted)]">
                  <span className="font-mono text-[var(--trk-text)]">LD-{r.loadNum}</span>
                  {appt ? <span> · {appt}</span> : null}
                  {r.stop.reference_number ? (
                    <span>
                      {" "}
                      · ref <span className="font-mono">{r.stop.reference_number}</span>
                    </span>
                  ) : null}
                  {r.stop.arrived_at ? <span> · Arrived {r.stop.arrived_at}</span> : null}
                  {r.stop.departed_at ? <span> · Departed {r.stop.departed_at}</span> : null}
                </div>
                {docsPending && loadForStop && docsIndicator(loadForStop).warn ? (
                  <div className="mt-1 inline-flex items-center gap-1 rounded border border-[var(--trk-warning)]/60 bg-[var(--trk-warning)]/10 px-1.5 py-0.5 text-[8px] font-medium text-[var(--trk-warning)]">
                    <span aria-hidden>◆</span> Docs pending
                  </div>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
      {rows.length > cap ? (
        <p className="mt-1 border-t border-[var(--trk-border)] pt-1.5 text-[9px] text-[var(--trk-text-muted)]">
          Showing first {cap} of {rows.length} stops.
        </p>
      ) : null}
    </div>
  );
}

function DriverRouteMerged({
  members,
  loadById,
}: {
  members: TripMemberLoad[];
  loadById: Map<number, Load>;
}) {
  const rows = buildMergedStopRows(members, loadById);
  if (rows.length === 0) {
    return <DriverRoutePlaceholder />;
  }
  return <TripMergedStopsTimeline members={members} loadById={loadById} title="Merged driver route" />;
}

function CockpitStatsSubbar({
  tabCounts,
  loadsOnSelectedTrip,
  warningsOnSelected,
  unassignedTrips,
}: {
  tabCounts: { active: number; assigned: number; in_progress: number };
  loadsOnSelectedTrip: number | null;
  warningsOnSelected: number;
  unassignedTrips: number;
}) {
  const pill =
    "rounded-full border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-0.5 text-[10px] text-[var(--trk-text-muted)]";
  const warnPill =
    warningsOnSelected > 0
      ? "rounded-full border border-[var(--trk-warning)] bg-[var(--trk-surface-2)] px-2 py-0.5 text-[10px] text-[var(--trk-text)]"
      : pill;
  const unPill =
    unassignedTrips > 0
      ? "rounded-full border border-[var(--trk-warning)]/80 bg-[var(--trk-warning)]/10 px-2 py-0.5 text-[10px] text-[var(--trk-text)]"
      : pill;
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-1.5 text-[10px] text-[var(--trk-text-muted)]">
      <span className="hidden font-mono text-[9px] text-[var(--trk-text-muted)] sm:inline">Summary</span>
      <span className={pill}>
        <span className="text-[var(--trk-success)]">●</span> Active{" "}
        <span className="font-mono font-semibold text-[var(--trk-text)]">{tabCounts.active}</span>
      </span>
      <span className={pill}>
        <span className="text-[var(--trk-accent)]">●</span> Assigned{" "}
        <span className="font-mono font-semibold text-[var(--trk-text)]">{tabCounts.assigned}</span>
      </span>
      <span className={pill}>
        <span className="text-[var(--trk-success)]">●</span> In progress{" "}
        <span className="font-mono font-semibold text-[var(--trk-text)]">{tabCounts.in_progress}</span>
      </span>
      <span className={unPill}>
        Unassigned planned{" "}
        <span className="font-mono font-semibold text-[var(--trk-warning)]">{unassignedTrips}</span>
      </span>
      <span className={pill}>
        Loads on trip{" "}
        <span className="font-mono font-semibold text-[var(--trk-text)]">{loadsOnSelectedTrip == null ? "—" : loadsOnSelectedTrip}</span>
      </span>
      <span className={warnPill}>
        Warnings <span className="font-mono font-semibold text-[var(--trk-warning)]">{warningsOnSelected}</span>
        <span className="ml-1 text-[9px] opacity-80">(cached)</span>
      </span>
    </div>
  );
}

function findActiveTripForDriver(personId: number, trips: TripListItem[]): TripListItem | null {
  const hits = trips.filter(
    (t) =>
      t.person_id === personId &&
      !t.cancelled_at &&
      ["planned", "assigned", "in_progress"].includes((t.status || "").toLowerCase()),
  );
  if (hits.length === 0) return null;
  return [...hits].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime())[0] ?? null;
}

function DriverCockpitCard({
  driver,
  trip,
  onPick,
}: {
  driver: Driver;
  trip: TripListItem | null;
  onPick: () => void;
}) {
  const card = buildDriverCardContent(driver, trip);
  const filterTitle = `Filter trips by ${driverFullName(driver)}`;
  const line4Full = `Location: ${card.line4Location} · ${card.line4Signal}`;

  return (
    <button
      type="button"
      className="w-full min-h-[88px] min-w-0 overflow-hidden border-b border-[var(--trk-border)] px-2.5 py-2.5 text-left hover:bg-[var(--trk-surface-2)]"
      onClick={onPick}
      title={filterTitle}
    >
      <div className="grid min-h-[72px] grid-cols-[40px_minmax(0,1fr)] gap-x-2.5 gap-y-0.5">
        <span
          className="row-span-4 flex h-10 w-10 shrink-0 items-center justify-center self-start rounded-full border border-[var(--trk-border-strong)] bg-[var(--trk-surface-2)] text-[12px] font-bold leading-none text-[var(--trk-heading)]"
          aria-hidden
        >
          {driverInitials(driver)}
        </span>
        <div className="col-start-2 flex min-w-0 items-start gap-1.5">
          <p
            className="flex min-w-0 flex-1 items-baseline gap-1 overflow-hidden text-[11px] leading-[1.35]"
            title={`${driverFullName(driver)} · ${driverRosterCode(driver)}`}
          >
            <span className="min-w-0 truncate font-semibold text-[var(--trk-text)]">{driverFullName(driver)}</span>
            <span className="shrink-0 text-[var(--trk-text-muted)]">·</span>
            <span className="shrink-0 font-mono text-[10px] text-[var(--trk-text-muted)]">{driverRosterCode(driver)}</span>
          </p>
          <span
            className={clsx(
              "mt-px max-w-[7.25rem] shrink-0 truncate rounded border px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-wide",
              card.badgeClass,
            )}
            title={card.badge}
          >
            {card.badge}
          </span>
        </div>
        <p className="col-start-2 min-w-0 text-[10px] leading-[1.35] text-[var(--trk-text-muted)]" title={card.line2}>
          {card.line2}
        </p>
        <p className="col-start-2 min-w-0 text-[10px] leading-[1.35] text-[var(--trk-text-muted)]" title={`Current: ${card.line3}`}>
          <span>Current: </span>
          <span className="text-[var(--trk-text)]">{card.line3}</span>
        </p>
        <p className="col-start-2 min-w-0 text-[10px] leading-[1.35] text-[var(--trk-text-muted)]" title={line4Full}>
          <span>Location: </span>
          <span className="text-[var(--trk-text)]">{card.line4Location}</span>
          <span> · </span>
          <span className="text-[var(--trk-text)]">{card.line4Signal}</span>
        </p>
      </div>
    </button>
  );
}

function DriverCockpitPanel({
  drivers,
  loading,
  error,
  tripsForMatch,
  onPickDriverName,
  railMode,
  onRailMode,
}: {
  drivers: Driver[];
  loading: boolean;
  error: string | null;
  tripsForMatch: TripListItem[];
  onPickDriverName: (name: string) => void;
  railMode: "available" | "all";
  onRailMode: (m: "available" | "all") => void;
}) {
  const tabBtn = (active: boolean) =>
    clsx(
      "flex-1 rounded border px-2 py-1 text-center text-[9px] font-semibold uppercase tracking-wide",
      active
        ? "border-[var(--trk-accent)] bg-[var(--trk-accent)]/12 text-[var(--trk-accent)]"
        : "border-transparent text-[var(--trk-text-muted)] hover:border-[var(--trk-border)]",
    );

  const renderRow = (d: Driver) => {
    const name = driverFullName(d);
    const trip = findActiveTripForDriver(d.id, tripsForMatch);
    return (
      <DriverCockpitCard key={d.id} driver={d} trip={trip} onPick={() => onPickDriverName(name)} />
    );
  };

  const available = drivers.filter((d) => !findActiveTripForDriver(d.id, tripsForMatch));
  const busy = drivers.filter((d) => findActiveTripForDriver(d.id, tripsForMatch));

  return (
    <aside className="flex min-h-0 min-w-0 flex-col border-[var(--trk-border)] bg-[var(--trk-bg)] lg:border-r">
      <div className="flex shrink-0 flex-col gap-1 border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">Drivers</span>
          <span className="rounded border border-dashed border-[var(--trk-border)] px-1 text-[7px] text-[var(--trk-text-muted)]">
            Rail
          </span>
        </div>
        <div className="flex gap-1">
          <button type="button" className={tabBtn(railMode === "available")} onClick={() => onRailMode("available")}>
            Available
          </button>
          <button type="button" className={tabBtn(railMode === "all")} onClick={() => onRailMode("all")}>
            All
          </button>
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {loading ? <p className="p-2 text-[10px] text-[var(--trk-text-muted)]">Loading drivers…</p> : null}
        {error ? <p className="p-2 text-[10px] text-[var(--trk-danger)]">{error}</p> : null}
        {!loading && !error && drivers.length === 0 ? (
          <p className="p-2 text-[10px] text-[var(--trk-text-muted)]">No drivers returned.</p>
        ) : null}
        {railMode === "available" ? (
          <>
            {available.length === 0 && !loading ? (
              <p className="p-2 text-[9px] text-[var(--trk-text-muted)]">No drivers match “available” for trips in this filter.</p>
            ) : null}
            {available.map(renderRow)}
          </>
        ) : (
          <>
            {busy.length > 0 ? (
              <>
                <div className="sticky top-0 z-[1] border-b border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-[8px] font-bold uppercase tracking-wider text-[var(--trk-accent)]">
                  On trip
                </div>
                {busy.map(renderRow)}
              </>
            ) : null}
            {available.length > 0 ? (
              <>
                <div className="sticky top-0 z-[1] border-b border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-[8px] font-bold uppercase tracking-wider text-[var(--trk-success)]">
                  Available
                </div>
                {available.map(renderRow)}
              </>
            ) : null}
          </>
        )}
      </div>
    </aside>
  );
}

function CommsCockpitPlaceholder({
  tab,
  onTab,
  tripLabel,
  driverHint,
}: {
  tab: "msgs" | "notes";
  onTab: (t: "msgs" | "notes") => void;
  tripLabel: string;
  driverHint?: string;
}) {
  const bubbleIn =
    "max-w-[92%] rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-[9px] leading-snug text-[var(--trk-text)]";
  const bubbleOut =
    "max-w-[92%] rounded-lg border border-[var(--trk-accent)]/40 bg-[var(--trk-accent)]/12 px-2 py-1.5 text-[9px] leading-snug text-[var(--trk-text)]";

  return (
    <aside className="flex min-h-0 min-w-0 flex-col border-[var(--trk-border)] bg-[var(--trk-bg)] lg:border-l">
      <div className="flex shrink-0 items-center gap-2 border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1.5">
        <span className="text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">Comms</span>
        <span className="rounded border border-dashed border-[var(--trk-border)] px-1 text-[8px] text-[var(--trk-text-muted)]">
          PREVIEW
        </span>
      </div>
      <div className="flex shrink-0 border-b border-[var(--trk-border)]">
        <button
          type="button"
          className={clsx(
            "flex-1 border-b-2 py-1.5 text-center text-[10px] font-medium",
            tab === "msgs"
              ? "border-[var(--trk-accent)] text-[var(--trk-accent)]"
              : "border-transparent text-[var(--trk-text-muted)]",
          )}
          onClick={() => onTab("msgs")}
        >
          Messages
        </button>
        <button
          type="button"
          className={clsx(
            "flex-1 border-b-2 py-1.5 text-center text-[10px] font-medium",
            tab === "notes"
              ? "border-[var(--trk-accent)] text-[var(--trk-accent)]"
              : "border-transparent text-[var(--trk-text-muted)]",
          )}
          onClick={() => onTab("notes")}
        >
          Notes
        </button>
      </div>
      <div className="shrink-0 border-b border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-[9px] text-[var(--trk-text-muted)]">
        Thread · <span className="font-mono text-[var(--trk-text)]">{tripLabel}</span>
        {driverHint ? (
          <>
            {" "}
            · <span className="text-[var(--trk-text)]">{driverHint}</span>
          </>
        ) : null}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {tab === "msgs" ? (
          <div className="space-y-2">
            <p className="text-[8px] font-semibold uppercase tracking-wide text-[var(--trk-warning)]">
              Illustrative layout only — not live data or send.
            </p>
            <div className="flex justify-start">
              <div className={bubbleIn}>
                <div className="mb-0.5 text-[8px] font-semibold text-[var(--trk-text-muted)]">
                  {driverHint ?? "Driver"} · 08:12
                </div>
                On site for pickup at DC-2. ETA to first delivery unchanged for {tripLabel}.
              </div>
            </div>
            <div className="flex justify-end">
              <div className={bubbleOut}>
                <div className="mb-0.5 text-[8px] font-semibold text-[var(--trk-accent)]">You · 08:14</div>
                Copy — hold dispatch on stop 3 until docs clear. (Preview text)
              </div>
            </div>
            <div className="flex justify-start">
              <div className={bubbleIn}>
                <div className="mb-0.5 text-[8px] font-semibold text-[var(--trk-text-muted)]">
                  {driverHint ?? "Driver"} · 08:19
                </div>
                10-4. Waiting on revised PO #.
              </div>
            </div>
            <div className="mt-3 space-y-1.5 border-t border-[var(--trk-border)] pt-2">
              <div className="text-[8px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">Other threads ··· soon</div>
              <div className="rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1 text-[9px] text-[var(--trk-text-muted)] opacity-70">
                TRP-XXXX · last message preview…
              </div>
              <div className="rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1 text-[9px] text-[var(--trk-text-muted)] opacity-70">
                TRP-YYYY · last message preview…
              </div>
            </div>
            <div className="mt-2 flex gap-1">
              <textarea
                readOnly
                disabled
                rows={2}
                className="min-h-0 flex-1 resize-none rounded border border-dashed border-[var(--trk-border)] bg-[var(--trk-surface)] p-1.5 text-[9px] text-[var(--trk-text-muted)]"
                placeholder="Message (disabled)"
              />
              <button
                type="button"
                className="shrink-0 self-end rounded border border-[var(--trk-border)] bg-[var(--trk-surface-2)] px-2 py-1 text-[9px] font-semibold text-[var(--trk-text-muted)] opacity-50"
                disabled
                title="Send is not available in this slice"
              >
                Send
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-2 text-[10px] text-[var(--trk-text-muted)]">
            <p>
              Aggregated dispatch notes may appear here later. Use <strong className="text-[var(--trk-text)]">Load Workspace</strong>{" "}
              for editable notes today.
            </p>
          </div>
        )}
      </div>
    </aside>
  );
}

export function LoadStackBlock({
  tripId,
  m,
  memOpen,
  expanded,
  onToggleExpand,
  load,
  loadLoading,
  loadErr,
  expandedStops,
  onToggleStop,
  onRefreshList,
  onDetailRefresh,
  tripStatus,
  onStopsChanged,
  btn,
  btnDanger,
}: {
  tripId: number;
  m: TripMemberLoad;
  memOpen: boolean;
  expanded: boolean;
  onToggleExpand: () => void;
  load: Load | null;
  loadLoading: boolean;
  loadErr: string | null;
  expandedStops: Set<string>;
  onToggleStop: (loadId: number, stopKey: string) => void;
  onRefreshList: () => void;
  onDetailRefresh: () => void;
  tripStatus: string;
  onStopsChanged: () => Promise<void>;
  btn: string;
  btnDanger: string;
}) {
  const location = useLocation();
  const loadLinkState = { returnTo: location.pathname + location.search };
  const broker = m.broker_name_snapshot ?? load?.broker_name_snapshot ?? load?.broker?.name ?? "—";
  const ref = m.broker_load_reference ?? load?.broker_load_reference ?? "—";
  const rateLine = `${formatMoney(m.rate ?? load?.rate)}${m.customer_rate != null || load?.customer_rate != null ? ` · cust ${formatMoney(m.customer_rate ?? load?.customer_rate)}` : ""}`;
  const route = load ? formatRouteFromStops(load.stops) : m.stop_route_summary || "Route pending — expand to load stops";
  const docs = docsIndicator(load);
  const statusTrip = m.status_within_trip || "—";

  return (
    <article className="rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] shadow-sm">
      <div
        role="button"
        tabIndex={0}
        className="flex w-full cursor-pointer flex-col gap-1 px-3 py-2 text-left hover:bg-[var(--trk-border)]/15"
        onClick={onToggleExpand}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onToggleExpand();
          }
        }}
      >
        <div className="flex gap-2">
          <div className="min-w-0 flex-1">
            <span className="text-[11px] font-bold tracking-tight text-[var(--trk-text)]">
              LOAD {m.load_number} · {broker}
            </span>
            <div className="mt-1 text-[10px] text-[var(--trk-text-muted)]">
              REF {ref} · {rateLine}{" "}
              <span className={docs.warn ? "text-[var(--trk-warning)]" : ""}>{docs.label}</span>
            </div>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-1">
            <div className="flex flex-wrap justify-end gap-0.5">
              <span
                className={clsx(
                  "rounded border px-1 py-0 text-[8px] font-bold uppercase",
                  docs.warn
                    ? "border-[var(--trk-warning)] text-[var(--trk-warning)]"
                    : "border-[var(--trk-success)] text-[var(--trk-success)]",
                )}
              >
                Docs
              </span>
              <span
                className={clsx(
                  "rounded border px-1 py-0 text-[8px] font-bold uppercase",
                  m.rate != null || load?.rate != null
                    ? "border-[var(--trk-success)] text-[var(--trk-success)]"
                    : "border-[var(--trk-border)] text-[var(--trk-text-muted)]",
                )}
              >
                Rate
              </span>
              <span className="rounded border border-dashed border-[var(--trk-border)] px-1 py-0 text-[8px] font-semibold uppercase text-[var(--trk-text-muted)]">
                Custody
              </span>
            </div>
            <span className="text-[10px] leading-none text-[var(--trk-text-muted)]">{expanded ? "▼" : "▶"}</span>
          </div>
        </div>
        <div className="text-[10px] text-[var(--trk-text)]">
          <span className="font-semibold text-[var(--trk-text-muted)]">Route: </span>
          {route}
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[9px]">
          <span className="rounded bg-[var(--trk-border)]/40 px-1.5 py-0.5 font-medium text-[var(--trk-text)]">On trip: {statusTrip}</span>
          <span className="rounded border border-dashed border-[var(--trk-border)] px-1.5 py-0.5 text-[var(--trk-text-muted)]">
            Custody ···
          </span>
          <span className="rounded border border-dashed border-[var(--trk-border)] px-1.5 py-0.5 text-[var(--trk-text-muted)]">
            Lifecycle ···
          </span>
          <span className="rounded border border-dashed border-[var(--trk-border)] px-1.5 py-0.5 text-[var(--trk-text-muted)]">
            Next: terminal / handoff ··· soon
          </span>
        </div>
        <div className="flex flex-wrap gap-1 pt-1" onClick={(e) => e.stopPropagation()}>
          <Link to={OPS.LOAD_DETAIL(m.load_id)} state={loadLinkState} className={btn} onClick={(e) => e.stopPropagation()}>
            Open in Load Workspace ↗
          </Link>
          {memOpen ? (
            <button
              type="button"
              className={btnDanger}
              onClick={async (e) => {
                e.stopPropagation();
                if (!window.confirm(`Remove load ${m.load_number} from trip?`)) return;
                try {
                  await removeLoadFromTrip(tripId, m.load_id);
                  onDetailRefresh();
                  onRefreshList();
                } catch (err: unknown) {
                  alert(err instanceof Error ? err.message : "Remove failed");
                }
              }}
            >
              Remove
            </button>
          ) : null}
          <span className={btn + " cursor-not-allowed opacity-50"} title="··· soon">
            Transfer ··· soon
          </span>
        </div>
      </div>
      {expanded ? (
        <div className="border-t border-[var(--trk-border)] bg-[var(--trk-bg)]/25 px-3 py-2">
          {loadLoading ? <p className="text-[9px] text-[var(--trk-text-muted)]">Loading load…</p> : null}
          {loadErr ? <p className="text-[9px] text-[var(--trk-danger)]">{loadErr}</p> : null}
          {load ? (
            <ExpandedLoadSummary
              load={load}
              onToggleStop={onToggleStop}
              expandedStops={expandedStops}
              tripId={tripId}
              tripStatus={tripStatus}
              membershipStatus={m.status_within_trip}
              onStopsChanged={onStopsChanged}
            />
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

