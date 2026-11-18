/**
 * Focused trip execution stack — shared by legacy Trip Container and Dispatch v31 shell.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { clsx } from "clsx";
import {
  cancelTrip,
  getLoad,
  getTrip,
  isOpenTripMembership,
  postTripExecutionSignal,
  type Load,
  type TripDetail,
  type TripListItem,
} from "@/api";
import { ConfirmEquipmentAction } from "@/components/equipment/ConfirmEquipmentAction";
import { formatMovementRouteSummary, isOperationalMovementJobType } from "@/dispatch/operationalMovementTrip";
import { OPS } from "@/routes";
import TripCustodyPanel from "./TripCustodyPanel";
import {
  AddLoadPanel,
  LoadStackBlock,
  OperationalTripCloseoutPanel,
  SlimAssignmentPanel,
} from "./tripContainerLoadPanels";
import {
  START_TRIP_CONFIRM_MESSAGE,
  assignmentEditable,
  canCancelTrip,
  canStartExecution,
  isPlannedOpenForMembership,
  nextActionSummary,
} from "./tripContainerOpsPolicy";

export function driverLine(t: TripListItem | TripDetail): string {
  if (t.driver) return `${t.driver.first_name ?? ""} ${t.driver.last_name ?? ""}`.trim() || "—";
  if (t.person_id != null) return `#${t.person_id}`;
  return "—";
}

export function truckLine(t: TripListItem | TripDetail): string {
  if (t.truck) return t.truck.unit_number;
  if (t.truck_id != null) return `#${t.truck_id}`;
  return "—";
}

export function trailerLine(t: TripListItem | TripDetail): string {
  if (t.trailer) return `${t.trailer.unit_number}${t.trailer.trailer_type ? ` · ${t.trailer.trailer_type}` : ""}`;
  if (t.trailer_id != null) return `#${t.trailer_id}`;
  return "—";
}

export function routeSummaryFromDetail(d: TripDetail | null): string | null {
  if (!d) return null;
  const movement = formatMovementRouteSummary(d.movement_origin, d.movement_destination);
  if (movement) return movement;
  const m = d.member_loads?.find((x) => isOpenTripMembership(x));
  return m?.stop_route_summary?.trim() || null;
}

export function routeSummaryLine(t: TripListItem): string {
  const movement = formatMovementRouteSummary(t.movement_origin, t.movement_destination);
  if (movement) return movement;
  const r = t.first_member?.stop_route_summary?.trim();
  if (r) return r;
  if (isOperationalMovementJobType(t.job_type)) return "Movement route pending";
  return "Route pending";
}

export function tripStatusBadgeClass(status: string): string {
  const s = (status || "").toLowerCase();
  if (s === "planned") return "bg-[var(--trk-border)] text-[var(--trk-text-muted)] border border-[var(--trk-border-strong)]";
  if (s === "assigned")
    return "border border-[var(--trk-accent)] bg-[var(--trk-surface-2)] text-[var(--trk-accent)]";
  if (s === "in_progress")
    return "border border-[var(--trk-success)] bg-[var(--trk-surface-2)] text-[var(--trk-success)]";
  if (s === "completed") return "bg-[var(--trk-surface)] text-[var(--trk-text-muted)] border border-[var(--trk-border)]";
  if (s === "cancelled")
    return "border border-[var(--trk-danger)] bg-[var(--trk-surface-2)] text-[var(--trk-danger)]";
  return "bg-[var(--trk-surface)] text-[var(--trk-text-muted)] border border-[var(--trk-border)]";
}

export type TripContainerFocusedExecutionProps = {
  tripId: number;
  listItem: TripListItem | null;
  detail: TripDetail | null;
  detailLoading: boolean;
  detailError: string | null;
  onRetryDetail: () => void;
  refreshTripDetail: (id: number) => void | Promise<void>;
  onRefreshList: () => void;
  variant?: "legacy" | "v31";
  /** Legacy-only: merged stops + driver route toggles live outside this slice in legacy shell. */
  showMemberLoads?: boolean;
};

export function TripContainerFocusedExecution({
  tripId,
  listItem,
  detail,
  detailLoading,
  detailError,
  onRetryDetail,
  refreshTripDetail,
  onRefreshList,
  variant = "legacy",
  showMemberLoads = true,
}: TripContainerFocusedExecutionProps) {
  const [showAssignment, setShowAssignment] = useState(false);
  const [showAddLoad, setShowAddLoad] = useState(false);
  const [showCancelConfirm, setShowCancelConfirm] = useState(false);
  const [showStartConfirm, setShowStartConfirm] = useState(false);
  const [expandedLoads, setExpandedLoads] = useState<Set<number>>(() => new Set());
  const [loadById, setLoadById] = useState<Map<number, Load>>(() => new Map());
  const [loadLoading, setLoadLoading] = useState<Set<number>>(() => new Set());
  const [loadError, setLoadError] = useState<Map<number, string>>(() => new Map());
  const [expandedStops, setExpandedStops] = useState<Set<string>>(() => new Set());

  useEffect(() => {
    setExpandedLoads(new Set());
    setExpandedStops(new Set());
    setShowAssignment(false);
    setShowAddLoad(false);
    setShowCancelConfirm(false);
    setShowStartConfirm(false);
    setLoadById(new Map());
    setLoadLoading(new Set());
    setLoadError(new Map());
  }, [tripId]);

  const btn =
    variant === "v31"
      ? "dispatch-v31__btn"
      : "rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-0.5 text-[10px] font-semibold text-[var(--trk-text-muted)] hover:bg-[var(--trk-border)] disabled:opacity-45";
  const btnPrimary =
    variant === "v31"
      ? "dispatch-v31__btn dispatch-v31__btn--primary"
      : "rounded border border-[var(--trk-heading)]/50 bg-[var(--trk-heading)]/15 px-2 py-0.5 text-[10px] font-semibold text-[var(--trk-heading)] hover:bg-[var(--trk-heading)]/25 disabled:opacity-45";
  const btnDanger =
    variant === "v31"
      ? "dispatch-v31__btn dispatch-v31__btn--danger"
      : "rounded border border-[var(--trk-danger)] bg-[var(--trk-surface-2)] px-2 py-0.5 text-[10px] font-semibold text-[var(--trk-danger)] hover:opacity-90 disabled:opacity-45";

  const orientation = detail ?? listItem;
  const routeStrip =
    (listItem && routeSummaryLine(listItem)) || routeSummaryFromDetail(detail) || "Route pending";
  const nextAct =
    orientation && "status" in orientation
      ? nextActionSummary({
          status: orientation.status,
          cancelled_at: "cancelled_at" in orientation ? orientation.cancelled_at : null,
          person_id: orientation.person_id ?? null,
          job_type: "job_type" in orientation ? orientation.job_type : null,
        })
      : "—";

  const activeMembers = useMemo(
    () => (detail?.member_loads ?? []).filter((m) => isOpenTripMembership(m)),
    [detail],
  );
  const historicalMembers = useMemo(
    () => (detail?.member_loads ?? []).filter((m) => !isOpenTripMembership(m)),
    [detail],
  );
  const memOpen = detail ? isPlannedOpenForMembership(detail) : false;

  const renderMemberBlock = (m: (typeof activeMembers)[0], membershipOpen: boolean) => (
    <LoadStackBlock
      key={m.trip_load_id}
      tripId={tripId}
      m={m}
      memOpen={membershipOpen}
      expanded={expandedLoads.has(m.load_id)}
      onToggleExpand={() => void toggleLoadExpand(m.load_id)}
      load={loadById.get(m.load_id) ?? null}
      loadLoading={loadLoading.has(m.load_id)}
      loadErr={loadError.get(m.load_id) ?? null}
      expandedStops={expandedStops}
      onToggleStop={(loadId, stopKey) => {
        const k = `${loadId}:${stopKey}`;
        setExpandedStops((prev) => {
          const n = new Set(prev);
          if (n.has(k)) n.delete(k);
          else n.add(k);
          return n;
        });
      }}
      onRefreshList={onRefreshList}
      onDetailRefresh={() => void refreshDetailState()}
      tripStatus={detail?.status ?? ""}
      onStopsChanged={async () => {
        const lo = await getLoad(m.load_id);
        setLoadById((current) => new Map(current).set(m.load_id, lo));
      }}
      btn={btn}
      btnDanger={btnDanger}
    />
  );

  const toggleLoadExpand = useCallback(
    async (loadId: number) => {
      setExpandedLoads((prev) => {
        const n = new Set(prev);
        if (n.has(loadId)) n.delete(loadId);
        else n.add(loadId);
        return n;
      });
      if (loadById.has(loadId)) return;
      setLoadLoading((s) => new Set(s).add(loadId));
      setLoadError((m) => {
        const x = new Map(m);
        x.delete(loadId);
        return x;
      });
      try {
        const lo = await getLoad(loadId);
        setLoadById((m) => new Map(m).set(loadId, lo));
      } catch (e: unknown) {
        setLoadError((m) => new Map(m).set(loadId, e instanceof Error ? e.message : "Failed to load"));
      } finally {
        setLoadLoading((s) => {
          const n = new Set(s);
          n.delete(loadId);
          return n;
        });
      }
    },
    [loadById],
  );

  const refreshDetailState = useCallback(async () => {
    await refreshTripDetail(tripId);
  }, [refreshTripDetail, tripId]);

  if (!orientation) {
    if (detailError) {
      return (
        <div
          className={variant === "v31" ? "dispatch-v31__focus dispatch-v31__panel mb-3 px-3 py-2" : "mb-3 rounded-lg border border-[var(--trk-border)] px-3 py-2"}
          data-testid="trip-container-focused-execution"
          data-trip-id={tripId}
        >
          <p className="text-[11px] text-[var(--trk-danger)]">
            {detailError}{" "}
            <button type="button" className={btn} onClick={onRetryDetail}>
              Retry trip
            </button>
          </p>
        </div>
      );
    }
    if (detailLoading || tripId != null) {
      return (
        <div
          className={variant === "v31" ? "dispatch-v31__focus dispatch-v31__panel mb-3 px-3 py-2" : "mb-3 rounded-lg border border-[var(--trk-border)] px-3 py-2"}
          data-testid="trip-container-focused-execution"
          data-trip-id={tripId}
          data-loading="true"
        >
          <p className="text-[11px] text-[var(--trk-text-muted)]">Loading trip detail…</p>
        </div>
      );
    }
    return null;
  }

  const shellClass =
    variant === "v31"
      ? "dispatch-v31__focus dispatch-v31__panel mb-3"
      : "mb-3 overflow-hidden rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] shadow-sm";

  return (
    <div className={shellClass} data-testid="trip-container-focused-execution" data-trip-id={tripId}>
      {detailError ? (
        <p className="mb-2 px-3 py-2 text-[11px] text-[var(--trk-danger)]">
          {detailError}{" "}
          <button type="button" className={btn} onClick={onRetryDetail}>
            Retry trip
          </button>
        </p>
      ) : null}

      <div className={variant === "v31" ? "dispatch-v31__ph" : "border-b border-[var(--trk-border)] bg-[var(--trk-surface-2)]/35 px-3 py-2.5"}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={clsx(
                  variant === "v31" ? "font-mono text-sm font-bold" : "font-mono text-lg font-bold leading-none tracking-tight text-[var(--trk-text)]",
                )}
              >
                {orientation.trip_number}
              </span>
              <span className={clsx("rounded px-2 py-0.5 text-[9px] font-bold uppercase tracking-wide", tripStatusBadgeClass(orientation.status))}>
                {orientation.status}
              </span>
              <span className="dispatch-v31__muted text-[10px]">Trip ID {tripId}</span>
            </div>
            <div className="mt-2 text-[10px] text-[var(--trk-text-muted)]">
              <span className="font-semibold text-[var(--trk-text)]">{driverLine(orientation)}</span>
              <span className="mx-1.5">·</span>
              <span className="font-mono">{truckLine(orientation)}</span>
              <span className="mx-1.5">·</span>
              <span className="font-mono">{trailerLine(orientation)}</span>
            </div>
            <div className="mt-1 text-[9px] text-[var(--trk-text-muted)]">
              {activeMembers.length} loads · {routeStrip} · Next: {nextAct}
            </div>
          </div>
          <div className="flex max-w-full flex-wrap justify-end gap-1">
            <button type="button" className={btn} onClick={() => setShowAssignment((v) => !v)}>
              {showAssignment ? "Hide reassign" : "Reassign"}
            </button>
            <button type="button" className={btn} onClick={() => setShowAddLoad((v) => !v)}>
              {showAddLoad ? "Hide add load" : "Add load"}
            </button>
            {detail && canCancelTrip(detail) ? (
              <button
                type="button"
                className={btnDanger}
                onClick={() => {
                  setShowStartConfirm(false);
                  setShowCancelConfirm(true);
                }}
              >
                Cancel
              </button>
            ) : null}
            <Link to={OPS.TRIP_DETAIL(tripId)} className={btn}>
              Workspace ↗
            </Link>
          </div>
        </div>
      </div>

      {detail && !detail.cancelled_at && ["assigned", "in_progress", "completed"].includes(detail.status) ? (
        <div className="border-b border-[var(--trk-border)] bg-[var(--trk-bg)]/25 px-3 py-2">
          <ConfirmEquipmentAction
            driverId={detail.operational_driver_id}
            truckId={detail.truck_id}
            trailerId={detail.trailer_id}
            allowConfirm={detail.status !== "completed"}
          />
        </div>
      ) : null}

      {showAssignment && detail ? (
        <div className="border-b border-[var(--trk-border)] bg-[var(--trk-bg)]/25 px-3 py-2">
          <SlimAssignmentPanel
            tripId={tripId}
            detail={detail}
            assignOk={assignmentEditable(detail)}
            onRefreshTripDetail={(id) => void refreshTripDetail(id)}
            onRefreshList={onRefreshList}
            btnPrimary={btnPrimary}
          />
        </div>
      ) : null}

      <section className="rounded-none border-b border-[var(--trk-border)] px-3 py-2">
        <div className="mb-1 text-[9px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">Execution</div>
        {showStartConfirm ? (
          <div className="mb-2 rounded border border-[var(--trk-warning)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-[9px] leading-snug" role="status">
            <p className="whitespace-pre-wrap">{START_TRIP_CONFIRM_MESSAGE}</p>
            <div className="mt-1.5 flex flex-wrap gap-1">
              <button type="button" className={btn} onClick={() => setShowStartConfirm(false)}>
                Go back
              </button>
              <button
                type="button"
                className={btnPrimary}
                data-testid="confirm-start-trip"
                disabled={!detail || !canStartExecution(detail)}
                onClick={async () => {
                  if (!detail || !canStartExecution(detail)) return;
                  try {
                    await postTripExecutionSignal(tripId, {
                      source: "dispatcher_manual",
                      reason_note: variant === "v31" ? "Dispatch v31 shell" : "Trip Container ops strip",
                    });
                    setShowStartConfirm(false);
                    await refreshTripDetail(tripId);
                    onRefreshList();
                  } catch (e: unknown) {
                    alert(e instanceof Error ? e.message : "Failed");
                  }
                }}
              >
                Confirm start
              </button>
            </div>
          </div>
        ) : null}
        {showCancelConfirm && detail && canCancelTrip(detail) ? (
          <div className="mb-2 rounded border border-[var(--trk-danger)] bg-[var(--trk-surface-2)] px-2 py-1.5 text-[9px]" role="status">
            <p>Cancel this planned trip container?</p>
            <div className="mt-1.5 flex flex-wrap gap-1">
              <button type="button" className={btn} onClick={() => setShowCancelConfirm(false)}>
                Go back
              </button>
              <button
                type="button"
                className={btnDanger}
                data-testid="confirm-cancel-trip"
                onClick={async () => {
                  try {
                    await cancelTrip(tripId);
                    setShowCancelConfirm(false);
                    await refreshTripDetail(tripId);
                    onRefreshList();
                  } catch (e: unknown) {
                    alert(e instanceof Error ? e.message : "Cancel failed");
                  }
                }}
              >
                Confirm cancel
              </button>
            </div>
          </div>
        ) : null}
        <div className="flex flex-wrap gap-1">
          <button
            type="button"
            className={btnPrimary}
            data-testid="start-trip-button"
            disabled={!detail || !canStartExecution(detail)}
            onClick={() => {
              if (!detail || !canStartExecution(detail)) return;
              setShowCancelConfirm(false);
              setShowStartConfirm(true);
            }}
          >
            Start Trip
          </button>
        </div>
        {detail ? (
          isOperationalMovementJobType(detail.job_type) ? (
            <OperationalTripCloseoutPanel
              trip={detail}
              btnPrimary={btnPrimary}
              onRefresh={async () => {
                const refreshed = await getTrip(detail.id);
                await refreshTripDetail(refreshed.id);
                onRefreshList();
              }}
            />
          ) : (
            <TripCustodyPanel
              trip={detail}
              onRefresh={async () => {
                await refreshTripDetail(detail.id);
                onRefreshList();
              }}
            />
          )
        ) : detailLoading ? (
          <p className="text-[10px] text-[var(--trk-text-muted)]">Loading trip detail for custody…</p>
        ) : null}
        {showAddLoad && detail ? (
          <AddLoadPanel
            tripId={tripId}
            memOpen={memOpen}
            onRefreshTripDetail={(id) => void refreshTripDetail(id)}
            onRefreshList={onRefreshList}
            btn={btn}
            btnPrimary={btnPrimary}
          />
        ) : null}
      </section>

      {showMemberLoads ? (
        <div className="space-y-3 px-3 py-2">
          <h2 className="text-[10px] font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
            Open member loads ({activeMembers.length})
          </h2>
          {activeMembers.length === 0 ? (
            <p className="text-[11px] text-[var(--trk-text-muted)]">No open loads on this trip.</p>
          ) : (
            activeMembers.map((m) => renderMemberBlock(m, memOpen))
          )}
          {historicalMembers.length > 0 ? (
            <>
              <h2 className="text-[10px] font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
                Historical membership ({historicalMembers.length}) — read-only
              </h2>
              <p className="text-[9px] text-[var(--trk-text-muted)]">
                Closed trip_load rows from GET /trips/{tripId}. Stops and POD expand for review; membership changes are not
                available on historical rows.
              </p>
              {historicalMembers.map((m) => renderMemberBlock(m, false))}
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
