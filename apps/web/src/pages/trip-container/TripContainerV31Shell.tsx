/**
 * Dispatch mockup v31 shell — layout + live reads + focused trip execution (Slice 2).
 * Opt-in via ?dispatch_v31=1. Default Trip Container remains legacy.
 */
import "./dispatch-v31.css";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  createPlannedTrip,
  getTrip,
  isOpenTripMembership,
  listDrivers,
  listFutureMovementPlans,
  listLoads,
  listTrips,
  type Driver,
  type Load,
  type TripDetail,
  type TripListItem,
} from "@/api";
import OperatorLoadStatusChip from "@/components/OperatorLoadStatusChip";
import { NewOperationalTripDialog } from "@/components/dispatch/NewOperationalTripDialog";
import { isOperationalMovementJobType } from "@/dispatch/operationalMovementTrip";
import {
  buildInboundRows,
  pickOpenTripForDriver,
} from "@/hooks/useDispatchHomeDashboard";
import { loadToDirectoryRow } from "@/loadWorkspace/draftListPresentation";
import { formatStopCityState, firstPickupStop, lastDropStop } from "@/utils/loadStops";
import { OPS } from "@/routes";
import {
  countLoadsByDispatchV31Filter,
  DISPATCH_V31_LOAD_FILTERS,
  loadMatchesDispatchV31Filter,
  loadMatchesResourceFilter,
  loadMatchesTodayFilter,
  tripIdsOnLoad,
  type DispatchV31LoadFilterKey,
} from "./dispatchV31LoadFilters";
import { mergeDispatchV31Search, parseDispatchV31FocusTripId } from "./dispatchV31TripFocus";
import { TripContainerFocusedExecution } from "./TripContainerFocusedExecution";
import { resolveFocusTripId } from "./tripContainerOpsPolicy";
import {
  fetchLoadTripRelations,
  LOAD_TRIP_DISCOVERY_LIMITATION,
  type LoadTripRelation,
  type LoadTripRelationsResult,
} from "./dispatchV31LoadTripRelations";

const LOAD_QUERY_STATUSES = [
  "ready",
  "unassigned",
  "assigned",
  "dispatched",
  "arrived_pickup",
  "in_transit",
  "arrived_delivery",
  "delivered",
  "cancelled",
];

function formatMoney(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  return new Intl.NumberFormat(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 2 }).format(n);
}

function driverName(d: Driver): string {
  return `${d.first_name ?? ""} ${d.last_name ?? ""}`.trim() || `Driver #${d.id}`;
}

function tripStatusBadgeClass(status: string): string {
  const s = (status || "").toLowerCase();
  if (s === "completed") return "dispatch-v31__badge";
  if (s === "planned") return "dispatch-v31__badge dispatch-v31__badge--amber";
  return "dispatch-v31__badge";
}

/** Keep trip list index in sync when deep-linking before listTrips refresh finishes. */
function tripListItemFromDetail(d: TripDetail): TripListItem {
  const openMembers = (d.member_loads ?? []).filter((m) => isOpenTripMembership(m));
  const first = openMembers[0] ?? d.member_loads?.[0];
  return {
    id: d.id,
    trip_number: d.trip_number,
    status: d.status,
    job_type: d.job_type,
    member_load_count: openMembers.length,
    movement_origin: d.movement_origin ?? null,
    movement_destination: d.movement_destination ?? null,
    driver: d.driver ?? null,
    truck: d.truck ?? null,
    trailer: d.trailer ?? null,
    person_id: d.person_id ?? d.driver?.id ?? null,
    truck_id: d.truck_id ?? d.truck?.id ?? null,
    trailer_id: d.trailer_id ?? d.trailer?.id ?? null,
    cancelled_at: d.cancelled_at ?? null,
    completed_at: d.completed_at ?? null,
    updated_at: d.updated_at,
    first_member: first
      ? {
          load_number: first.load_number,
          stop_route_summary: first.stop_route_summary ?? null,
        }
      : null,
  } as TripListItem;
}

function upsertTripListItem(prev: TripListItem[], detail: TripDetail): TripListItem[] {
  const item = tripListItemFromDetail(detail);
  if (prev.some((t) => t.id === item.id)) {
    return prev.map((t) => (t.id === item.id ? { ...t, ...item } : t));
  }
  return [...prev, item];
}

export function TripContainerV31Shell() {
  const navigate = useNavigate();
  const location = useLocation();
  const classicHref = useMemo(() => {
    const params = new URLSearchParams(location.search);
    params.delete("dispatch_v31");
    const q = params.toString();
    return q ? `${OPS.TRIP_CONTAINER}?${q}` : OPS.TRIP_CONTAINER;
  }, [location.search]);

  const [searchInput, setSearchInput] = useState("");
  const [searchDebounced, setSearchDebounced] = useState("");
  const [resourceFilter, setResourceFilter] = useState("");
  const [todayOnly, setTodayOnly] = useState(false);
  const [loadFilter, setLoadFilter] = useState<DispatchV31LoadFilterKey>("all");
  const [expandedLoads, setExpandedLoads] = useState<Set<number>>(() => new Set());
  const [expandedOpsTrips, setExpandedOpsTrips] = useState<Set<number>>(() => new Set());
  const [newTripOpen, setNewTripOpen] = useState(false);
  const [newTripMenuOpen, setNewTripMenuOpen] = useState(false);
  const [commsTab, setCommsTab] = useState<"msgs" | "notes">("msgs");

  const [loads, setLoads] = useState<Load[]>([]);
  const [trips, setTrips] = useState<TripListItem[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [inbound, setInbound] = useState<ReturnType<typeof buildInboundRows>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [focusedTripId, setFocusedTripId] = useState<number | null>(() =>
    parseDispatchV31FocusTripId(location.search),
  );
  const [tripDetailById, setTripDetailById] = useState<Map<number, TripDetail>>(() => new Map());
  const [tripDetailLoading, setTripDetailLoading] = useState(
    () => parseDispatchV31FocusTripId(location.search) != null,
  );
  const [tripDetailError, setTripDetailError] = useState<string | null>(null);

  const [loadTripRelations, setLoadTripRelations] = useState<Map<number, LoadTripRelationsResult>>(() => new Map());
  const [loadRelationsLoading, setLoadRelationsLoading] = useState<Set<number>>(() => new Set());
  const [loadRelationsError, setLoadRelationsError] = useState<Map<number, string>>(() => new Map());

  const setFocusTrip = useCallback(
    (tripId: number | null) => {
      const id = resolveFocusTripId(tripId);
      setFocusedTripId(id);
      navigate(
        { pathname: location.pathname, search: mergeDispatchV31Search(location.search, id) },
        { replace: true },
      );
    },
    [location.pathname, location.search, navigate],
  );

  useEffect(() => {
    const id = parseDispatchV31FocusTripId(location.search);
    setFocusedTripId(id);
    if (id != null) {
      setExpandedOpsTrips((prev) => new Set(prev).add(id));
      setTripDetailLoading(true);
    } else {
      setTripDetailLoading(false);
    }
  }, [location.search]);

  const refreshTripDetail = useCallback(async (id: number) => {
    try {
      const d = await getTrip(id);
      setTripDetailById((m) => new Map(m).set(id, d));
      setTrips((prev) => upsertTripListItem(prev, d));
      setTripDetailError(null);
    } catch (e: unknown) {
      setTripDetailError(e instanceof Error ? e.message : "Failed to load trip");
    }
  }, []);

  useEffect(() => {
    if (focusedTripId == null) {
      setTripDetailLoading(false);
      setTripDetailError(null);
      return;
    }
    let cancelled = false;
    setTripDetailLoading(true);
    setTripDetailError(null);
    void (async () => {
      try {
        const d = await getTrip(focusedTripId);
        if (!cancelled) {
          setTripDetailById((m) => new Map(m).set(focusedTripId, d));
          setTrips((prev) => upsertTripListItem(prev, d));
        }
      } catch (e: unknown) {
        if (!cancelled) setTripDetailError(e instanceof Error ? e.message : "Failed to load trip");
      } finally {
        if (!cancelled) setTripDetailLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [focusedTripId]);

  useEffect(() => {
    const t = setTimeout(() => setSearchDebounced(searchInput), 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    const q = searchDebounced.trim() || undefined;
    try {
      const [loadRes, planned, assigned, inProgress, driverList, fmpRes] = await Promise.all([
        listLoads({ page: 1, size: 80, search: q, status: LOAD_QUERY_STATUSES }),
        listTrips({ page: 1, size: 100, search: q, status: "planned" }),
        listTrips({ page: 1, size: 100, search: q, status: "assigned" }),
        listTrips({ page: 1, size: 100, search: q, status: "in_progress" }),
        listDrivers({ limit: 200 }),
        listFutureMovementPlans({ page: 1, size: 40 }).catch(() => ({ items: [], total: 0, page: 1, size: 40 })),
      ]);
      const tripMap = new Map<number, TripListItem>();
      for (const batch of [planned.items, assigned.items, inProgress.items]) {
        for (const t of batch) {
          if (t.cancelled_at) continue;
          tripMap.set(t.id, t);
        }
      }
      const tripItems = [...tripMap.values()];
      setLoads(loadRes.items ?? []);
      setTrips(tripItems);
      setDrivers(driverList);
      setInbound(buildInboundRows(fmpRes.items ?? [], tripItems));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load dispatch data");
    } finally {
      setLoading(false);
    }
  }, [searchDebounced]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const tripById = useMemo(() => {
    const m = new Map<number, TripListItem>();
    for (const t of trips) m.set(t.id, t);
    return m;
  }, [trips]);

  const tripResourceIndex = useMemo(() => {
    const m = new Map<number, { driver?: string; truck?: string; trailer?: string }>();
    for (const t of trips) {
      const driver = t.driver ? `${t.driver.first_name} ${t.driver.last_name}`.trim() : "";
      m.set(t.id, {
        driver,
        truck: t.truck?.unit_number ?? (t.truck_id != null ? String(t.truck_id) : ""),
        trailer: t.trailer?.unit_number ?? (t.trailer_id != null ? String(t.trailer_id) : ""),
      });
    }
    return m;
  }, [trips]);

  const filterCounts = useMemo(() => countLoadsByDispatchV31Filter(loads), [loads]);

  const visibleLoads = useMemo(() => {
    const q = searchDebounced.trim().toLowerCase();
    return loads.filter((load) => {
      if (!loadMatchesDispatchV31Filter(load, loadFilter)) return false;
      if (!loadMatchesTodayFilter(load, todayOnly)) return false;
      if (!loadMatchesResourceFilter(load, resourceFilter, tripResourceIndex)) return false;
      if (!q) return true;
      const row = loadToDirectoryRow(load);
      return row.searchBlob.includes(q) || row.loadNumber.toLowerCase().includes(q);
    });
  }, [loads, loadFilter, todayOnly, resourceFilter, tripResourceIndex, searchDebounced]);

  const operationalTrips = useMemo(() => {
    return trips.filter((t) => {
      if (t.cancelled_at || t.completed_at) return false;
      if ((t.member_load_count ?? 0) === 0) return true;
      return isOperationalMovementJobType(t.job_type);
    });
  }, [trips]);

  const toggleOpsTripExpand = (tripCardId: number) => {
    setExpandedOpsTrips((prev) => {
      const n = new Set(prev);
      if (n.has(tripCardId)) n.delete(tripCardId);
      else n.add(tripCardId);
      return n;
    });
  };

  const toggleExpand = (load: Load) => {
    const id = load.id;
    setExpandedLoads((prev) => {
      const n = new Set(prev);
      const opening = !n.has(id);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      if (opening && !loadTripRelations.has(id) && !loadRelationsLoading.has(id)) {
        setLoadRelationsLoading((s) => new Set(s).add(id));
        setLoadRelationsError((m) => {
          const x = new Map(m);
          x.delete(id);
          return x;
        });
        void fetchLoadTripRelations(load)
          .then((rel) => {
            setLoadTripRelations((m) => new Map(m).set(id, rel));
          })
          .catch((e: unknown) => {
            setLoadRelationsError((m) =>
              new Map(m).set(id, e instanceof Error ? e.message : "Failed to load trip relationships"),
            );
          })
          .finally(() => {
            setLoadRelationsLoading((s) => {
              const n2 = new Set(s);
              n2.delete(id);
              return n2;
            });
          });
      }
      return n;
    });
  };

  const renderLoadTripTripline = (
    rel: LoadTripRelation,
    load: Load,
    row: ReturnType<typeof loadToDirectoryRow>,
    historical: boolean,
  ) => {
    const tid = rel.tripId;
    const t = tripById.get(tid);
    return (
      <div
        key={`${historical ? "hist" : "open"}-${tid}`}
        className={`dispatch-v31__tripline ${focusedTripId === tid ? "dispatch-v31__tripline--focused" : ""}`}
        data-testid={historical ? `dispatch-v31-hist-trip-${tid}` : `dispatch-v31-focus-trip-${tid}`}
      >
        <b>{t?.trip_number ?? rel.tripNumber}</b>
        <span className={tripStatusBadgeClass(t?.status ?? rel.tripStatus)}>{t?.status ?? rel.tripStatus}</span>
        {historical ? (
          <span className="dispatch-v31__badge dispatch-v31__badge--amber" title="Closed trip_load membership">
            Historical
          </span>
        ) : (
          <span className="dispatch-v31__badge">Open membership</span>
        )}
        <span className="dispatch-v31__muted text-[10px]">On trip: {rel.statusWithinTrip}</span>
        <span className="dispatch-v31__muted">
          {t?.driver ? `${t.driver.first_name ?? ""} ${t.driver.last_name ?? ""}`.trim() || "—" : "—"} · Trk{" "}
          {t?.truck?.unit_number ?? "—"} · Trl {t?.trailer?.unit_number ?? "—"}
        </span>
        <span className="dispatch-v31__muted">{formatMovementRoute(t) ?? row.route}</span>
        <button
          type="button"
          className="dispatch-v31__btn dispatch-v31__btn--primary ml-auto"
          data-testid={`dispatch-v31-work-trip-${tid}`}
          onClick={(e) => {
            e.stopPropagation();
            setFocusTrip(tid);
          }}
        >
          Work trip
        </button>
        <Link to={OPS.TRIP_DETAIL(tid)} className="dispatch-v31__btn" onClick={(e) => e.stopPropagation()}>
          Workspace ↗
        </Link>
      </div>
    );
  };

  const onNewFreightTrip = useCallback(async () => {
    setNewTripMenuOpen(false);
    setNewTripOpen(true);
  }, []);

  const focusedListItem = useMemo(
    () => (focusedTripId != null ? tripById.get(focusedTripId) ?? null : null),
    [focusedTripId, tripById],
  );
  const focusedDetail = focusedTripId != null ? tripDetailById.get(focusedTripId) ?? null : null;

  return (
    <div className="dispatch-v31 flex min-h-0 flex-1 flex-col" data-testid="dispatch-v31-shell">
      <div className="dispatch-v31__note">
        <b>Dispatch v31 preview.</b> Live reads and trip execution reuse classic Trip Container handlers. Default UI:{" "}
        <Link to={classicHref} className="text-[var(--trk-accent)] underline">
          classic Trip Container
        </Link>
        . Remove <code className="text-[var(--trk-text)]">?dispatch_v31=1</code> to switch back.
      </div>

      <header className="dispatch-v31__bar">
        <h1>Dispatch</h1>
        <input
          className="dispatch-v31__search"
          type="search"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          placeholder="Search loads, trips, drivers, brokers…"
          data-testid="dispatch-v31-search"
        />
        <span className="dispatch-v31__spacer" />
        <div className="relative">
          <button
            type="button"
            className="dispatch-v31__btn"
            onClick={() => setNewTripMenuOpen((v) => !v)}
            data-testid="dispatch-v31-new-trip-menu"
          >
            + New trip ▾
          </button>
          {newTripMenuOpen ? (
            <div className="absolute right-0 top-full z-20 mt-1 min-w-[220px] rounded-md border border-[var(--trk-border)] bg-[var(--trk-surface)] p-1 shadow-lg">
              <button type="button" className="block w-full px-2 py-2 text-left text-[11px] hover:bg-[var(--trk-surface-2)]" onClick={() => void onNewFreightTrip()}>
                Freight Trip (with or without a Load)
              </button>
              <button
                type="button"
                className="block w-full px-2 py-2 text-left text-[11px] hover:bg-[var(--trk-surface-2)]"
                onClick={() => {
                  setNewTripMenuOpen(false);
                  setNewTripOpen(true);
                }}
              >
                Empty / yard / reposition (dialog)
              </button>
            </div>
          ) : null}
        </div>
        <button
          type="button"
          className="dispatch-v31__btn dispatch-v31__btn--primary"
          onClick={() => navigate(OPS.LOAD_NEW)}
          data-testid="dispatch-v31-new-load"
        >
          New load
        </button>
      </header>

      {error ? (
        <p className="px-3 py-2 text-[11px] text-[var(--trk-danger)]">
          {error}{" "}
          <button type="button" className="dispatch-v31__btn" onClick={() => void refresh()}>
            Retry
          </button>
        </p>
      ) : null}

      <div className="dispatch-v31__layout dispatch-v31__main-scroll">
        <aside>
          <section className="dispatch-v31__panel">
            <div className="dispatch-v31__ph">
              Drivers <span className="dispatch-v31__badge">{drivers.length}</span>
            </div>
            {loading ? <p className="dispatch-v31__compact dispatch-v31__muted">Loading…</p> : null}
            {drivers.map((d) => {
              const trip = pickOpenTripForDriver(trips, d.id);
              const busy = trip != null;
              return (
                <div
                  key={d.id}
                  className={`dispatch-v31__driver ${busy ? "dispatch-v31__driver--busy" : ""}`}
                  onClick={() => setResourceFilter(driverName(d))}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") setResourceFilter(driverName(d));
                  }}
                >
                  <div className="dispatch-v31__avatar">{d.first_name?.[0] ?? "?"}</div>
                  <div>
                    <b>{driverName(d)}</b>
                    <div className="dispatch-v31__muted text-[10px]">
                      {busy ? "On trip" : "Available"}
                      {trip?.truck?.unit_number ? ` · Trk ${trip.truck.unit_number}` : ""}
                    </div>
                    {trip ? (
                      <div className="dispatch-v31__muted text-[10px]">
                        {trip.trip_number}{" "}
                        <Link
                          to={OPS.TRIP_DETAIL(trip.id)}
                          className="text-[var(--trk-accent)] underline"
                          onClick={(e) => e.stopPropagation()}
                        >
                          Open trip
                        </Link>
                      </div>
                    ) : null}
                  </div>
                </div>
              );
            })}
            <div className="dispatch-v31__footer">Select driver to filter loads. Trip actions: classic view or Trip Workspace.</div>
          </section>

          <section className="dispatch-v31__panel">
            <div className="dispatch-v31__ph">
              Inbound to the yard <span className="dispatch-v31__badge">{inbound.length}</span>
            </div>
            {inbound.length === 0 ? (
              <p className="dispatch-v31__compact dispatch-v31__muted">No inbound yard rows from open future plans.</p>
            ) : (
              inbound.slice(0, 6).map((row) => (
                <div key={row.key} className="dispatch-v31__compact">
                  <b>
                    {row.tripNumber ?? "Trip"} · {row.loadNumber ?? "Load"}
                  </b>
                  <div className="dispatch-v31__muted">ETA {row.etaLabel}</div>
                  <div className="dispatch-v31__actions">
                    {row.tripId ? (
                      <Link to={OPS.TRIP_DETAIL(row.tripId)} className="dispatch-v31__btn">
                        Open Trip
                      </Link>
                    ) : null}
                    {row.fmpPlanId ? (
                      <Link to={OPS.FUTURE_MOVEMENT_PLAN_DETAIL(row.fmpPlanId)} className="dispatch-v31__btn">
                        Plan
                      </Link>
                    ) : null}
                  </div>
                </div>
              ))
            )}
          </section>

          <section className="dispatch-v31__panel">
            <div className="dispatch-v31__ph">
              Trailers at yards <span className="dispatch-v31__badge">—</span>
            </div>
            <p className="dispatch-v31__compact dispatch-v31__muted">
              Yard placement list not connected in Slice 1. Only a confirmed physical drop places trailers here; planned
              Trip assignment does not.
            </p>
          </section>
        </aside>

        <main className="dispatch-v31__panel">
          <div className="dispatch-v31__ph">
            Loads / Trip operations {loading ? <span className="dispatch-v31__muted">Loading…</span> : null}
          </div>
          <div className="dispatch-v31__filters" data-testid="dispatch-v31-load-filters">
            {DISPATCH_V31_LOAD_FILTERS.map(({ key, label }) => (
              <button
                key={key}
                type="button"
                className={`dispatch-v31__filter ${loadFilter === key ? "dispatch-v31__filter--on" : ""}`}
                onClick={() => setLoadFilter(key)}
              >
                {label} <b>{filterCounts[key]}</b>
              </button>
            ))}
          </div>
          <div className="dispatch-v31__toolbar">
            <label className="dispatch-v31__muted">
              Today{" "}
              <input type="checkbox" checked={todayOnly} onChange={(e) => setTodayOnly(e.target.checked)} />
            </label>
            <input
              className="dispatch-v31__search"
              style={{ maxWidth: 250 }}
              value={resourceFilter}
              onChange={(e) => setResourceFilter(e.target.value)}
              placeholder="Filter driver, truck, trailer…"
            />
            <button
              type="button"
              className="dispatch-v31__btn"
              onClick={() => {
                setResourceFilter("");
                setSearchInput("");
                setTodayOnly(false);
                setLoadFilter("all");
              }}
            >
              Clear filters
            </button>
          </div>

          {focusedTripId != null ? (
            <div data-testid="dispatch-v31-trip-focus" data-trip-id={String(focusedTripId)}>
              <TripContainerFocusedExecution
                tripId={focusedTripId}
                listItem={focusedListItem}
                detail={focusedDetail}
                detailLoading={tripDetailLoading}
                detailError={tripDetailError}
                onRetryDetail={() => void refreshTripDetail(focusedTripId)}
                refreshTripDetail={(id) => void refreshTripDetail(id)}
                onRefreshList={() => void refresh()}
                variant="v31"
                showMemberLoads
              />
            </div>
          ) : (
            <p className="dispatch-v31__compact dispatch-v31__muted px-2">
              Select a trip on a load card or operational trip below to work assignment, start/complete, custody, stops, and
              membership.
            </p>
          )}

          <div className="dispatch-v31__cards" data-testid="dispatch-v31-load-cards">
            {visibleLoads.length === 0 && !loading ? (
              <p className="dispatch-v31__muted">No matching loads.</p>
            ) : null}
            {visibleLoads.map((load) => {
              const row = loadToDirectoryRow(load);
              const pointerIds = tripIdsOnLoad(load);
              const relations = loadTripRelations.get(load.id);
              const relLoading = loadRelationsLoading.has(load.id);
              const relErr = loadRelationsError.get(load.id);
              const open = expandedLoads.has(load.id);
              const stops = load.stops ?? [];
              const headTripLabel = relations
                ? `${relations.open.length} open · ${relations.historical.length} historical`
                : `${pointerIds.length} pointer${pointerIds.length === 1 ? "" : "s"} (expand for full list)`;
              return (
                <article
                  key={load.id}
                  className={`dispatch-v31__load ${open ? "dispatch-v31__load--open" : ""}`}
                >
                  <div className="dispatch-v31__head" onClick={() => toggleExpand(load)}>
                    <b>{row.loadNumber}</b>
                    <span>
                      {(load.broker_name_snapshot || "—").trim()} · {headTripLabel}
                    </span>
                    <span className="dispatch-v31__route">{row.route}</span>
                    <OperatorLoadStatusChip load={row.operatorStatus} />
                  </div>
                  <div className="dispatch-v31__body">
                    <div className="grid gap-2 sm:grid-cols-3">
                      <div className="rounded border border-[var(--trk-border)] p-2">
                        <div className="text-[10px] uppercase text-[var(--trk-text-muted)]">Pickup</div>
                        {formatStopCityState(firstPickupStop(stops)) || load.pickup_location || "—"}
                      </div>
                      <div className="rounded border border-[var(--trk-border)] p-2">
                        <div className="text-[10px] uppercase text-[var(--trk-text-muted)]">Delivery</div>
                        {formatStopCityState(lastDropStop(stops)) || load.delivery_location || "—"}
                      </div>
                      <div className="rounded border border-[var(--trk-border)] p-2">
                        <div className="text-[10px] uppercase text-[var(--trk-text-muted)]">Rate</div>
                        {formatMoney(load.rate)}
                      </div>
                    </div>
                    {relLoading ? (
                      <p className="dispatch-v31__muted mt-2">Loading trip memberships from trip_loads…</p>
                    ) : null}
                    {relErr ? (
                      <p className="mt-2 text-[10px] text-[var(--trk-danger)]">
                        {relErr}{" "}
                        <button
                          type="button"
                          className="dispatch-v31__btn"
                          onClick={(e) => {
                            e.stopPropagation();
                            if (loadRelationsLoading.has(load.id)) return;
                            setLoadRelationsLoading((s) => new Set(s).add(load.id));
                            void fetchLoadTripRelations(load)
                              .then((rel) => setLoadTripRelations((m) => new Map(m).set(load.id, rel)))
                              .catch((err: unknown) =>
                                setLoadRelationsError((m) =>
                                  new Map(m).set(load.id, err instanceof Error ? err.message : "Failed"),
                                ),
                              )
                              .finally(() =>
                                setLoadRelationsLoading((s) => {
                                  const n2 = new Set(s);
                                  n2.delete(load.id);
                                  return n2;
                                }),
                              );
                          }}
                        >
                          Retry
                        </button>
                      </p>
                    ) : null}
                    {relations?.incompleteDiscovery ? (
                      <p className="mt-2 text-[10px] text-[var(--trk-warning)]" data-testid="dispatch-v31-trip-discovery-limit">
                        {relations.discoveryNote || LOAD_TRIP_DISCOVERY_LIMITATION}
                      </p>
                    ) : null}
                    {!relations && !relLoading && pointerIds.length === 0 ? (
                      <p className="dispatch-v31__muted mt-2">Expand to discover trips for this load (membership via GET /trips).</p>
                    ) : null}
                    {relations ? (
                      <>
                        <div className="mt-3 text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
                          Current / planned trips ({relations.open.length})
                        </div>
                        {relations.open.length === 0 ? (
                          <p className="dispatch-v31__muted">No open trip_load membership for this load.</p>
                        ) : (
                          relations.open.map((rel) => renderLoadTripTripline(rel, load, row, false))
                        )}
                        <div className="mt-3 text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
                          Historical trip membership ({relations.historical.length})
                        </div>
                        {relations.historical.length === 0 ? (
                          <p className="dispatch-v31__muted">No closed memberships returned for this load.</p>
                        ) : (
                          relations.historical.map((rel) => renderLoadTripTripline(rel, load, row, true))
                        )}
                      </>
                    ) : null}
                    {!relations && pointerIds.length > 0 ? (
                      <>
                        <div className="mt-3 text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
                          Load row pointers ({pointerIds.length}) — expand for full membership list
                        </div>
                        {pointerIds.map((tid) => {
                          const t = tripById.get(tid);
                          return renderLoadTripTripline(
                            {
                              tripId: tid,
                              tripNumber: t?.trip_number ?? `#${tid}`,
                              tripStatus: t?.status ?? "—",
                              membershipScope: "open",
                              statusWithinTrip: "—",
                              completedAt: null,
                              removedAt: null,
                            },
                            load,
                            row,
                            false,
                          );
                        })}
                      </>
                    ) : null}
                    <div className="dispatch-v31__actions">
                      <Link to={OPS.LOAD_DETAIL(load.id)} className="dispatch-v31__btn dispatch-v31__btn--primary">
                        Edit Load
                      </Link>
                      <Link to={OPS.LOAD_DETAIL(load.id)} className="dispatch-v31__btn">
                        Rate confirmation (workspace)
                      </Link>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>

          <div className="dispatch-v31__ph" style={{ borderTop: "1px solid var(--trk-border)" }}>
            Operational Trips — no commercial Load{" "}
            <span className="dispatch-v31__badge dispatch-v31__badge--amber">{operationalTrips.length}</span>
          </div>
          <div className="dispatch-v31__cards" data-testid="dispatch-v31-ops-trips">
            {operationalTrips.map((t) => {
              const open = expandedOpsTrips.has(t.id) || focusedTripId === t.id;
              return (
                <article
                  key={t.id}
                  className={`dispatch-v31__tripcard ${open ? "dispatch-v31__tripcard--open" : ""} ${focusedTripId === t.id ? "dispatch-v31__tripline--focused" : ""}`}
                >
                  <div
                    className="dispatch-v31__head"
                    onClick={() => {
                      toggleOpsTripExpand(t.id);
                      setFocusTrip(t.id);
                    }}
                  >
                    <b>{t.trip_number}</b>
                    <span>{t.job_type}</span>
                    <span className="dispatch-v31__route">{formatMovementRoute(t) ?? "—"}</span>
                    <span className={tripStatusBadgeClass(t.status)}>{t.status}</span>
                  </div>
                  <div className="dispatch-v31__body">
                    <div className="dispatch-v31__actions">
                      <button
                        type="button"
                        className="dispatch-v31__btn dispatch-v31__btn--primary"
                        data-testid={`dispatch-v31-focus-ops-trip-${t.id}`}
                        onClick={() => setFocusTrip(t.id)}
                      >
                        Work trip
                      </button>
                      <Link to={OPS.TRIP_DETAIL(t.id)} className="dispatch-v31__btn">
                        Open Trip Workspace
                      </Link>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </main>

        <aside>
          <section className="dispatch-v31__panel">
            <div className="dispatch-v31__ph">
              Messages <span className="dispatch-v31__badge dispatch-v31__badge--amber">PREVIEW</span>
            </div>
            <div className="flex gap-1 p-2">
              <button
                type="button"
                className={`dispatch-v31__btn ${commsTab === "msgs" ? "dispatch-v31__btn--primary" : ""}`}
                onClick={() => setCommsTab("msgs")}
              >
                Messages
              </button>
              <button
                type="button"
                className={`dispatch-v31__btn ${commsTab === "notes" ? "dispatch-v31__btn--primary" : ""}`}
                onClick={() => setCommsTab("notes")}
              >
                Notes
              </button>
            </div>
            {commsTab === "msgs" ? (
              <div className="p-2 text-[10px] text-[var(--trk-text-muted)]">
                <p className="font-semibold uppercase text-[var(--trk-warning)]">Design preview — not live messaging.</p>
                <p className="mt-2">Reply (design preview)</p>
                <textarea
                  readOnly
                  disabled
                  rows={2}
                  className="mt-1 w-full resize-none rounded border border-dashed border-[var(--trk-border)] bg-[var(--trk-surface)] p-2"
                  placeholder="Type a mock message"
                />
                <button type="button" className="dispatch-v31__btn mt-2" disabled title="Preview only">
                  Send preview
                </button>
              </div>
            ) : (
              <p className="p-2 text-[10px] text-[var(--trk-text-muted)]">
                Notes preview. Editable notes remain in Load Workspace.
              </p>
            )}
          </section>
        </aside>
      </div>

      <NewOperationalTripDialog
        open={newTripOpen}
        onClose={() => setNewTripOpen(false)}
        onCreated={(trip) => {
          setNewTripOpen(false);
          navigate(OPS.TRIP_DETAIL(trip.id));
        }}
        onCreateEmptyFreightTrip={() => {
          setNewTripOpen(false);
          void (async () => {
            try {
              const t = await createPlannedTrip({});
              navigate(OPS.TRIP_DETAIL(t.id));
            } catch {
              /* Slice 2: inline error */
            }
          })();
        }}
      />
    </div>
  );
}

function formatMovementRoute(t: TripListItem | undefined): string | null {
  if (!t) return null;
  const o = (t.movement_origin ?? "").trim();
  const d = (t.movement_destination ?? "").trim();
  if (o && d) return `${o} → ${d}`;
  if (t.first_member?.stop_route_summary) return t.first_member.stop_route_summary;
  return null;
}
