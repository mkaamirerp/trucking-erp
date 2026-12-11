import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listLoads, type Load, type LoadStop } from "@/api";
import DispatchUnassignedLoadAssignRow from "@/components/dispatch/DispatchUnassignedLoadAssignRow";
import { useDispatchHomeDashboard, type DriverAvailabilityRow } from "@/hooks/useDispatchHomeDashboard";
import { useScreenState, useScrollMemory, useUserSetting } from "@/lib/screenState";
import { deriveOperatorLoadStatus, type OperatorLoadStatusLabel } from "@/loads/operatorLoadStatus";
import { loadToDirectoryRow } from "@/loadWorkspace/draftListPresentation";
import { OPS } from "@/routes";
import { formatStopCityState, sortedStops } from "@/utils/loadStops";
import { formatPhone } from "../lib/formatPhone";
import "./dispatch-v28.css";

/**
 * Dispatch — the working screen (Load MASTER §0.4). Layout, spacing and colours follow
 * docs/load_trip/dispatch_mockup_v28_parser_fields.html. Live data only; nothing here is sample data.
 * Assignment reuses DispatchUnassignedLoadAssignRow (same API calls and rules as before).
 */

type FilterKey = "all" | "un" | "as" | "tr" | "de" | "ca";
const GROUPS: { key: Exclude<FilterKey, "all">; label: OperatorLoadStatusLabel; cls: string; chip: string }[] = [
  { key: "un", label: "Unassigned", cls: "s-un", chip: "un" },
  { key: "as", label: "Assigned", cls: "s-as", chip: "as" },
  { key: "tr", label: "In transit", cls: "s-di", chip: "di" },
  { key: "de", label: "Delivered", cls: "s-de", chip: "dl" },
  { key: "ca", label: "Cancelled", cls: "s-ca", chip: "ca" },
];

function groupOf(load: Load): Exclude<FilterKey, "all"> | null {
  const d = deriveOperatorLoadStatus(loadToDirectoryRow(load).operatorStatus);
  if (d.kind !== "known") return null;
  return GROUPS.find((g) => g.label === d.label)?.key ?? null; // Draft loads are not dispatched
}

const dash = <span className="muted">—</span>;

function money(load: Load): string | null {
  if (load.rate == null) return null;
  const n = Number(load.rate).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `$${n}`;
}

function CurrencyTag({ load }: { load: Load }) {
  return load.currency ? <> {load.currency}</> : <span className="muted"> · currency not set</span>;
}

function stopLine(s: LoadStop): string {
  return [s.street, [s.city, s.state_or_province].filter(Boolean).join(", "), s.postal_code].filter(Boolean).join(", ");
}

function shortDate(iso: string | null | undefined, withYear = true): string {
  if (!iso) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return iso;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  const base = d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  return !withYear || d.getFullYear() === new Date().getFullYear() ? base : `${base}, ${m[1]}`;
}

function when(s: LoadStop): string {
  return [shortDate(s.appointment_date), s.appointment_time_text].filter(Boolean).join(", ");
}

function driverNameOf(load: Load): string {
  if (load.driver) return `${load.driver.first_name} ${load.driver.last_name}`.trim();
  return load.active_membership_driver_name || load.open_planned_trip_driver_name || "";
}

function pickupWhen(load: Load): string {
  const pu = sortedStops(load.stops).find((x) => x.stop_type.toUpperCase() === "PICKUP");
  return pu ? [shortDate(pu.appointment_date, false), pu.appointment_time_text].filter(Boolean).join(", ") : "";
}

function routeOf(load: Load): { text: string; drops: number; pickups: number } {
  const stops = sortedStops(load.stops);
  const pu = stops.find((s) => s.stop_type.toUpperCase() === "PICKUP");
  const drops = stops.filter((s) => s.stop_type.toUpperCase() === "DELIVERY");
  const from = formatStopCityState(pu);
  const to = drops.length > 1 ? `${drops.length} deliveries` : formatStopCityState(drops[0]);
  const pickups = stops.filter((x) => x.stop_type.toUpperCase() === "PICKUP").length;
  return { text: `${pickups > 1 ? `${pickups} pickups` : from || "—"} → ${to || "—"}`, drops: drops.length, pickups };
}

function StopBlock({ s, n, kind }: { s: LoadStop; n: number; kind: "pu" | "dl" }) {
  const label = kind === "pu" ? "Pickup" : "Delivery";
  return (
    <div className={`st ${kind}`}>
      <span className="n">{n}</span>
      <span className="ty">{label}</span>
      <span>
        {s.facility_name || <span className="muted">Facility not provided</span>}
        <br />
        {stopLine(s) || <span className="muted">Address not provided</span>}
        {s.reference_number ? (
          <>
            <br />
            <span className="stop-reference">
              <span className="ref-label">{label} #:</span> <strong>{s.reference_number}</strong>
            </span>
          </>
        ) : null}
        {when(s) ? (
          <>
            <br />
            <span className="muted">{when(s)}</span>
          </>
        ) : null}
      </span>
      <span className="muted"></span>
    </div>
  );
}

function LoadCard({
  load,
  open,
  onToggle,
  catalog,
  onAssigned,
}: {
  load: Load;
  open: boolean;
  onToggle: () => void;
  catalog: ReturnType<typeof useDispatchHomeDashboard>["assignCatalog"];
  onAssigned: () => void;
}) {
  const g = GROUPS.find((x) => x.key === groupOf(load))!;
  const stops = sortedStops(load.stops);
  const pickups = stops.filter((s) => s.stop_type.toUpperCase() === "PICKUP");
  const drops = stops.filter((s) => s.stop_type.toUpperCase() === "DELIVERY");
  const route = routeOf(load);
  const driver = driverNameOf(load);
  const broker = load.broker?.name || load.broker_name_snapshot || "";
  const ref = load.broker_load_reference || "";
  const trailerReq = [load.trailer_type, load.trailer_size ? `${String(load.trailer_size).replace(/\s*ft\.?$/i, "")} ft` : ""].filter(Boolean).join(" · ");
  const tripId = load.active_trip_id ?? load.open_planned_trip_id ?? null;
  const tripLabel = load.active_membership_trip_number || load.open_planned_trip_number || load.trip_number || null;
  const rate = money(load);
  return (
    <div className={`acc ${g.cls}${open ? " open" : ""}`} data-testid={`dispatch-load-${load.id}`}>
      <div className="head" onClick={onToggle}>
        <span className="id">{load.load_number || `Load ${load.id}`}</span>
        <span className="muted hide" title={[broker, ref].filter(Boolean).join(" · ")}>{[broker, ref].filter(Boolean).join(" · ") || "—"}</span>
        <span title={route.text}>
          {route.text}
          {route.pickups > 1 ? <span className="multi">{route.pickups} PICKUPS</span> : null}
          {route.drops > 1 ? <span className="multi">{route.drops} DROPS</span> : null}
        </span>
        <span className="hide" title={g.key === "un" ? pickupWhen(load) : driver}>{g.key === "un" ? (pickupWhen(load) ? `PU ${pickupWhen(load)}` : "—") : driver}</span>
        <span className={`chip ${g.chip}`}>{g.label}</span>
        <span className="caret">▶</span>
      </div>
      {open ? (
        <div className="body">
          <div className="load-section load-summary">
            <div className="cols load-facts">
              <div>
                <h5>Driver</h5>
                <div className="fact-value">
                  {driver ? (
                    <>
                      {driver}
                      {load.driver?.phone ? (<><br /><span className="muted">{formatPhone(load.driver.phone)}</span></>) : null}
                    </>
                  ) : (
                    <span className="muted">Not assigned</span>
                  )}
                </div>
              </div>
              <div>
                <h5>Truck / Trailer</h5>
                <div className="fact-value">
                  {load.truck || load.trailer ? (
                    <>
                      {load.truck ? `Truck ${load.truck.unit_number}` : null}
                      {load.trailer ? (<><br /><span className="muted">Trailer {load.trailer.unit_number}</span></>) : null}
                    </>
                  ) : dash}
                </div>
              </div>
              <div>
                <h5>Rate</h5>
                <div className="fact-value">
                  {rate ? (<>Broker {rate}<CurrencyTag load={load} /></>) : dash}
                  {load.customer_rate != null ? (<><br />Customer {`$${Number(load.customer_rate).toLocaleString("en-US", { minimumFractionDigits: 2 })}`}<CurrencyTag load={load} /></>) : null}
                  {load.miles != null ? (<><br /><span className="muted">{load.miles} mi</span></>) : null}
                </div>
              </div>
              <div>
                <h5>Rate confirmation</h5>
                <div className="fact-value">{load.verification_extracted_text ? "Parsed rate confirmation on file" : dash}</div>
              </div>
              <div>
                <h5>Notes</h5>
                <div className="fact-value">{load.internal_notes?.trim() || dash}</div>
              </div>
            </div>
            <div className="load-requirements">
              <div>
                <h5>Required trailer</h5>
                <div className="requirement-value">{trailerReq || <span className="muted">Not specified</span>}</div>
              </div>
              <div>
                <h5>Temperature</h5>
                <div className={`requirement-value${load.temperature_requirement ? " cold" : ""}`}>
                  {load.temperature_requirement?.trim() || <span className="muted">Not specified</span>}
                </div>
              </div>
            </div>
          </div>

          <div className="load-section commercial-stops">
            <div className="load-section-title">Pickup / Delivery</div>
            {stops.length === 0 ? (
              <span className="muted">No stops on this load.</span>
            ) : (
              <div className="stops">
                {pickups.map((s, i) => <StopBlock key={s.id} s={s} n={stops.indexOf(s) + 1} kind="pu" />)}
                {drops.map((s) => <StopBlock key={s.id} s={s} n={stops.indexOf(s) + 1} kind="dl" />)}
              </div>
            )}
          </div>

          <div className="load-section load-operations">
            <div className="load-section-title">Trips / Operations</div>
            {g.key === "un" ? (
              <DispatchUnassignedLoadAssignRow
                variant="dispatch"
                row={{
                  kind: "unassigned_load", id: load.id, loadNumber: load.load_number || `Load ${load.id}`,
                  brokerReference: ref, pickupLabel: "", origin: "", destination: "", href: OPS.LOAD_DETAIL(load.id), badge: "Unassigned",
                }}
                expanded
                onToggleExpand={() => undefined}
                drivers={catalog.drivers}
                trucks={catalog.trucks}
                trailers={catalog.trailers}
                onAssigned={onAssigned}
              />
            ) : tripId ? (
              <div>
                Trip <Link className="link" to={OPS.TRIP_DETAIL(tripId)}>{tripLabel || `#${tripId}`}</Link>
                <span className="muted"> · opens the Trip Container</span>
              </div>
            ) : (
              <span className="muted">No open trip.</span>
            )}
          </div>

          <div className="load-section load-pod">
            <div className="load-section-title">Proof of delivery (POD)</div>
            <Link className="link" to={OPS.LOAD_DETAIL(load.id)}>Open the load to view POD documents</Link>
          </div>

          <div className="load-section load-actions">
            <div className="actions">
              <Link className="btn" to={OPS.LOAD_DETAIL(load.id)}>Edit load</Link>
              {tripId ? <Link className="btn" to={OPS.TRIP_DETAIL(tripId)}>Open trip</Link> : null}
              {g.key === "un" ? <button className="btn" type="button" disabled title="Not wired yet">Split load</button> : null}
              {g.key === "as" || g.key === "tr" ? <button className="btn" type="button" disabled title="Not wired yet">Reassign…</button> : null}
              {g.key !== "de" && g.key !== "ca" ? <button className="btn danger" type="button" disabled title="Not wired yet">Cancel load</button> : null}
            </div>
            <div className="hint">Edit load opens the load page. Split load, Reassign and Cancel load are not wired yet.</div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function DriverCard({ row }: { row: DriverAvailabilityRow }) {
  const d = row.driver;
  const [open, setOpen] = useScreenState(`dispatch.driverOpen.${d.id}`, false);
  const tone =
    row.status === "available" ? { c: "blue", label: "AVAILABLE" }
    : row.status === "executing" ? { c: "", label: "ON TRIP" }
    : row.status === "scheduled" ? { c: "amber", label: "SCHEDULED" }
    : row.status === "license_blocked" ? { c: "red", label: "LICENCE" }
    : { c: "red", label: "UNVERIFIED" };
  const name = `${d.first_name} ${d.last_name}`.trim().toUpperCase();
  const off = { disabled: true, title: "Not connected yet" } as const;
  return (
    <div className={`dc ${tone.c}${open ? " open" : ""}`}>
      <div className="dc-head" onClick={() => setOpen((v) => !v)}>
        <div className="photo">
          <svg viewBox="0 0 64 64"><rect fill="#1a2635" height="64" width="64" /><circle cx="32" cy="24" fill="#7f91a8" r="12" /><path d="M11 62c2-15 10-23 21-23s19 8 21 23" fill="#586b82" /></svg>
        </div>
        <div style={{ minWidth: 0 }}>
          <div className="name-row"><span className="unit">{row.truckLabel || "NO UNIT"}</span><span className="dname" title={name}>{name}</span></div>
          <div className="line2">
            <span className={`pill ${tone.c}`}>{tone.label}</span>
            {row.tripNumber ? <span className="trip">{row.tripNumber}</span> : null}
          </div>
          <div className="route">{row.licenseWarning ?? "Location not available · Next appointment —"}</div>
        </div>
        <div className="icons" onClick={(e) => e.stopPropagation()}>
          <button className="icon" type="button" {...off}>⌖</button>
          {d.phone ? <a className="icon" href={`tel:${d.phone}`} title="Phone">☎</a> : <button className="icon" type="button" {...off}>☎</button>}
          {d.email ? <a className="icon" href={`mailto:${d.email}`} title="Email">✉</a> : <button className="icon" type="button" {...off}>✉</button>}
          <button className="icon" type="button" {...off}>💬</button>
        </div>
        <button className="chev" type="button">›</button>
      </div>
      <div className="dc-details">
        <div className="dbody">
          <div className="quick">
            <div className="info"><div className="k">Truck / Trailer</div><div className="v">{row.truckLabel || "—"}</div></div>
            <div className="info"><div className="k">Location</div><div className="v">—</div></div>
            <div className="info"><div className="k">HOS Drive</div><div className="v">—</div></div>
            <div className="info"><div className="k">Available After</div><div className="v" style={{ color: "var(--blue)" }}>{row.status === "available" ? "Now" : "—"}</div></div>
          </div>
          <div className="drill">
            <button className="action" type="button" {...off}><b>Location</b><span>Map / GPS</span></button>
            <button className="action" type="button" {...off}><b>Trip</b><span>Edit / save</span></button>
            <button className="action" type="button" {...off}><b>Messages</b><span>Conversation</span></button>
            <button className="action" type="button" {...off}><b>Driver</b><span>Profile / compliance</span></button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function DispatchPage() {
  const navigate = useNavigate();
  const home = useDispatchHomeDashboard();
  const [loads, setLoads] = useState<Load[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadsShown, setLoadsShown] = useState(false);
  const [filter, setFilter] = useScreenState<FilterKey>("dispatch.filter", "all");
  const [openId, setOpenId] = useScreenState<number | null>("dispatch.openId", null);
  const [q, setQ] = useScreenState("dispatch.q", "");
  const [zoom, setZoom] = useUserSetting("dispatch.zoom", 1);
  const loadsRef = useRef<HTMLDivElement>(null);
  const driversRef = useRef<HTMLDivElement>(null);
  // The drivers panel and the assign row change the page height, so wait for both fetches.
  useScrollMemory("dispatch.loads", loadsRef, loadsShown && !home.loading);
  useScrollMemory("dispatch.drivers", driversRef, !home.loading && home.drivers.length > 0);

  const fetchLoads = useCallback(async () => {
    try {
      setLoads((await listLoads({ size: 200 })).items);
      setLoadsShown(true);
      setLoadError(null);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Could not load loads.");
    }
  }, []);
  useEffect(() => {
    void fetchLoads();
  }, [fetchLoads]);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const out: { load: Load; g: Exclude<FilterKey, "all"> }[] = [];
    for (const load of loads) {
      const g = groupOf(load);
      if (!g) continue;
      if (needle) {
        const blob = [load.load_number, load.broker_load_reference, load.broker?.name, load.broker_name_snapshot, driverNameOf(load), routeOf(load).text]
          .filter(Boolean).join(" ").toLowerCase();
        if (!blob.includes(needle)) continue;
      }
      out.push({ load, g });
    }
    const order = GROUPS.map((x) => x.key);
    out.sort((a, b) => order.indexOf(a.g) - order.indexOf(b.g) || b.load.id - a.load.id);
    return out;
  }, [loads, q]);

  const count = (k: FilterKey) => (k === "all" ? rows.length : rows.filter((r) => r.g === k).length);
  const shown = rows.filter((r) => filter === "all" || r.g === filter);
  const refreshAll = () => {
    void fetchLoads();
    home.refetch();
  };

  return (
    <div className="dsp" style={{ zoom }} data-testid="dispatch-page">
      <div className="bar">
        <h1>Dispatch</h1>
        <input className="search" placeholder="Search loads, drivers…" value={q} onChange={(e) => setQ(e.target.value)} />
        <span className="spacer" />
        <button className="btn" type="button" onClick={() => setZoom(Math.max(0.8, +(zoom - 0.1).toFixed(2)))}>A−</button>
        <button className="btn" type="button" onClick={() => setZoom(Math.min(1.4, +(zoom + 0.1).toFixed(2)))}>A+</button>
        <button className="btn" type="button" onClick={() => void document.documentElement.requestFullscreen?.()}>⛶ Full screen</button>
        <button className="btn primary" type="button" onClick={() => navigate(OPS.LOAD_NEW)}>New load</button>
      </div>
      {loadError ? <div className="note">{loadError}</div> : null}
      <div className="layout">
        <aside>
          <div className="panel">
            <div className="ph">Drivers <span className="badge">{home.drivers.length}</span></div>
            <div className="scroll" ref={driversRef} style={{ maxHeight: 520, paddingBottom: 6 }}>
              {home.loading && !home.drivers.length ? <div className="inb muted">Loading drivers…</div> : null}
              {!home.loading && !home.drivers.length ? <div className="inb muted">No active drivers.</div> : null}
              {home.drivers.map((r) => <DriverCard key={r.driver.id} row={r} />)}
            </div>
            <div className="dfoot">
              <span>Drag an available driver onto a load to assign</span>
              <Link className="link" to="/operations/people">Drivers tab →</Link>
            </div>
          </div>
          <div className="panel">
            <div className="ph">Inbound to the yard <span className="badge">{home.inbound.length}</span></div>
            {home.inbound.length === 0 ? (
              <div className="inb muted">No inbound yard trips.</div>
            ) : (
              home.inbound.map((r) => (
                <div className="inb" key={r.key}>
                  <div className="row"><b>{r.tripNumber ?? "Trip"}</b><span className="muted">ETA {r.etaLabel}</span></div>
                  <div className="row">
                    <span>{r.loadNumber ?? "Load"}</span>
                    <Link className="link" to={r.tripId ? OPS.TRIP_DETAIL(r.tripId) : OPS.FUTURE_MOVEMENT_PLAN_DETAIL(r.fmpPlanId!)}>Open</Link>
                  </div>
                </div>
              ))
            )}
          </div>
        </aside>

        <main className="panel">
          <div className="ph">
            <div className="fbar">
              <button className={`fc${filter === "all" ? " on" : ""}`} data-f="all" type="button" onClick={() => setFilter("all")}>All<b>{count("all")}</b></button>
              {GROUPS.map((g) => (
                <button key={g.key} className={`fc ${g.chip}${filter === g.key ? " on" : ""}`} type="button" onClick={() => setFilter(g.key)}>
                  {g.label}<b>{count(g.key)}</b>
                </button>
              ))}
            </div>
          </div>
          <div ref={loadsRef} style={{ padding: "8px 10px 2px" }}>
            {shown.length === 0 ? <div className="muted" style={{ padding: "10px 2px" }}>No loads in this view.</div> : null}
            {shown.map(({ load }) => (
              <LoadCard
                key={load.id}
                load={load}
                open={openId === load.id}
                onToggle={() => setOpenId((c) => (c === load.id ? null : load.id))}
                catalog={home.assignCatalog}
                onAssigned={refreshAll}
              />
            ))}
          </div>
        </main>

        <aside>
          <div className="panel">
            <div className="ph">Messages <span className="badge amber">0 unread</span></div>
            <div className="scroll" style={{ maxHeight: 250 }}>
              <div className="inb muted" style={{ padding: 10 }}>No conversations. Driver messaging is not connected yet.</div>
            </div>
            <div style={{ borderTop: "1px solid var(--border)" }}>
              <div className="ph" style={{ border: 0, paddingBottom: 0 }}>
                <span>No conversation selected <small className="muted" style={{ fontWeight: 400, display: "block" }}>Conversation history will appear here</small></span>
              </div>
              <div className="thread">
                <div className="qr">
                  <button className="btn" type="button" disabled>10-4</button>
                  <button className="btn" type="button" disabled>Call me</button>
                  <button className="btn" type="button" disabled>Please send the POD photo</button>
                </div>
                <div className="reply">
                  <input placeholder="Messaging is not connected" disabled />
                  <button className="btn primary" type="button" disabled>Send</button>
                </div>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
