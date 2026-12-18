import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { listLoads, type Load } from "@/api";
import { firstPickupAppointmentDate, formatRouteFromStops } from "@/utils/loadStops";

const STATUS_LABELS: Record<string, string> = {
  unassigned: "Unassigned",
  assigned: "Assigned",
  dispatched: "Dispatched",
  arrived_pickup: "At Pickup",
  in_transit: "In Transit",
  arrived_delivery: "At Delivery",
  delivered: "Delivered",
  issue_hold: "Issue/Hold",
};

function formatDate(d: string | null | undefined): string {
  if (!d) return "—";
  try {
    return new Date(d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  } catch {
    return String(d);
  }
}

function formatDateTime(d: string | null | undefined): string {
  if (!d) return "—";
  try {
    return new Date(d).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
  } catch {
    return String(d);
  }
}

const TH = "px-4 py-2 text-left text-[var(--trk-text-muted)] font-medium";
const TD = "px-4 py-2 text-xs text-[var(--trk-text-muted)]";

/** Loads this truck or trailer was assigned to (moved from the Fleet list's expanded row, 2026-12-18). */
export default function AssignmentHistory({ kind, id }: { kind: "truck" | "trailer"; id: number }) {
  const nav = useNavigate();
  const [loads, setLoads] = useState<Load[] | null>(null);

  useEffect(() => {
    let live = true;
    const param = kind === "truck" ? { truck_id: id } : { trailer_id: id };
    listLoads({ ...param, page: 1, size: 100 })
      .then((r) => live && setLoads(r.items ?? []))
      .catch(() => live && setLoads([]));
    return () => { live = false; };
  }, [kind, id]);

  return (
    <div className="flex-1 rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] overflow-hidden">
      <div className="px-4 py-2 border-b border-[var(--trk-border)] text-xs font-semibold text-[var(--trk-text-muted)]">
        Assignment history — loads this {kind} was assigned to
      </div>
      {loads === null ? (
        <div className="px-4 py-6 text-center text-[var(--trk-text-muted)] text-sm">Loading…</div>
      ) : loads.length === 0 ? (
        <div className="px-4 py-6 text-center text-[var(--trk-text-muted)] text-sm">No loads assigned yet. Assign from Dispatch.</div>
      ) : (
        <table className="min-w-full text-xs">
          <thead>
            <tr className="border-b border-[var(--trk-border)]">
              {["Load #", "Trip #", "Route (stops)", "1st pickup date", "Status", "Truck", "Trailer", "Updated"].map((h) => <th key={h} className={TH}>{h}</th>)}
            </tr>
          </thead>
          <tbody>
            {loads.map((load) => (
              <tr key={load.id} className="border-t border-[var(--trk-border)] hover:bg-[var(--trk-bg)]/50 cursor-pointer" onClick={() => nav(`/loads/${load.id}`)}>
                <td className="px-4 py-2 text-xs font-medium text-[var(--trk-heading)]">#{load.load_number}</td>
                <td className={TD}>{load.trip_number?.trim() || "—"}</td>
                <td className={TD}>{formatRouteFromStops(load.stops)}</td>
                <td className={TD}>{formatDate(firstPickupAppointmentDate(load.stops))}</td>
                <td className="px-4 py-2 text-xs">
                  <span className="px-2 py-0.5 rounded bg-[var(--trk-surface-2)] text-[var(--trk-text-muted)] text-[10px]">{STATUS_LABELS[load.status ?? ""] ?? load.status ?? "—"}</span>
                </td>
                <td className={TD}>{load.truck ? `Truck ${load.truck.unit_number}` : "—"}</td>
                <td className={TD}>{load.trailer ? `Trailer ${load.trailer.unit_number}` : "—"}</td>
                <td className={TD}>{formatDateTime(load.updated_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
