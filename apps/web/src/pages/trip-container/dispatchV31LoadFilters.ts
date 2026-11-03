import type { Load } from "@/api";
import { deriveOperatorLoadStatus, type OperatorLoadStatusLabel } from "@/loads/operatorLoadStatus";
import { loadToDirectoryRow } from "@/loadWorkspace/draftListPresentation";
import { allRelationsForDisplay, loadRowTripPointerIds, type LoadTripRelationsResult } from "./dispatchV31LoadTripRelations";

export type DispatchV31LoadFilterKey =
  | "all"
  | "unassigned"
  | "assigned"
  | "transit"
  | "delivered"
  | "cancelled";

export const DISPATCH_V31_LOAD_FILTERS: { key: DispatchV31LoadFilterKey; label: string }[] = [
  { key: "all", label: "All" },
  { key: "unassigned", label: "Unassigned" },
  { key: "assigned", label: "Assigned" },
  { key: "transit", label: "In transit" },
  { key: "delivered", label: "Delivered" },
  { key: "cancelled", label: "Cancelled" },
];

function operatorLabel(load: Load): OperatorLoadStatusLabel | "unknown" {
  const row = loadToDirectoryRow(load);
  const derived = deriveOperatorLoadStatus(row.operatorStatus);
  if (derived.kind === "known") return derived.label;
  return "unknown";
}

export function dispatchV31FilterKeyForLoad(load: Load): DispatchV31LoadFilterKey | "other" {
  const label = operatorLabel(load);
  switch (label) {
    case "Unassigned":
      return "unassigned";
    case "Assigned":
      return "assigned";
    case "In transit":
      return "transit";
    case "Delivered":
      return "delivered";
    case "Cancelled":
      return "cancelled";
    default:
      return "other";
  }
}

export function countLoadsByDispatchV31Filter(loads: Load[]): Record<DispatchV31LoadFilterKey, number> {
  const counts: Record<DispatchV31LoadFilterKey, number> = {
    all: loads.length,
    unassigned: 0,
    assigned: 0,
    transit: 0,
    delivered: 0,
    cancelled: 0,
  };
  for (const load of loads) {
    const key = dispatchV31FilterKeyForLoad(load);
    if (key !== "other" && key !== "all") counts[key] += 1;
  }
  return counts;
}

export function loadMatchesDispatchV31Filter(load: Load, filter: DispatchV31LoadFilterKey): boolean {
  if (filter === "all") return true;
  return dispatchV31FilterKeyForLoad(load) === filter;
}

/** Trip ids from load row pointers only — not full membership history. */
export function tripIdsOnLoad(load: Load): number[] {
  return loadRowTripPointerIds(load);
}

export function loadMatchesResourceFilter(
  load: Load,
  query: string,
  tripById: Map<number, { driver?: string; truck?: string; trailer?: string }>,
  relations?: LoadTripRelationsResult,
): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  const tripIds = relations ? allRelationsForDisplay(relations).map((r) => r.tripId) : tripIdsOnLoad(load);
  for (const id of tripIds) {
    const t = tripById.get(id);
    if (!t) continue;
    const blob = [t.driver, t.truck, t.trailer].filter(Boolean).join(" ").toLowerCase();
    if (blob.includes(q)) return true;
  }
  const row = loadToDirectoryRow(load);
  if (row.searchBlob.includes(q)) return true;
  if (row.driver.toLowerCase().includes(q)) return true;
  return false;
}

export function loadMatchesTodayFilter(load: Load, todayOnly: boolean): boolean {
  if (!todayOnly) return true;
  const day = new Date().toDateString();
  const updated = load.updated_at ? new Date(load.updated_at).toDateString() : "";
  return updated === day;
}
