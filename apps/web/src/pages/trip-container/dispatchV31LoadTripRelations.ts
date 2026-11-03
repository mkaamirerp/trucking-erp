import { getTrip, isOpenTripMembership, listTrips, type Load, type TripDetail, type TripListItem } from "@/api";

/** One load↔trip membership row from authoritative trip_loads (via GET /trips/{id}). */
export type LoadTripRelation = {
  tripId: number;
  tripNumber: string;
  tripStatus: string;
  membershipScope: "open" | "historical";
  statusWithinTrip: string;
  completedAt: string | null;
  removedAt: string | null;
};

export type LoadTripRelationsResult = {
  open: LoadTripRelation[];
  historical: LoadTripRelation[];
  /** True when search pagination, safety cap, or getTrip validation could not complete. */
  incompleteDiscovery: boolean;
  discoveryNote: string;
};

export const TRIP_SEARCH_PAGE_SIZE = 100;
/** Max listTrips pages per load search (bounded requests). */
export const TRIP_SEARCH_MAX_PAGES = 10;

export const LOAD_TRIP_DISCOVERY_LIMITATION =
  "Trip membership is discovered via load row pointers plus paginated GET /trips search by load number, " +
  "then validated on each trip's member_loads. There is no load-scoped membership list API.";

export type LoadTripRelationsApi = {
  listTrips: typeof listTrips;
  getTrip: typeof getTrip;
};

export type TripSearchCollectionOptions = {
  pageSize?: number;
  maxPages?: number;
};

export type TripSearchCollectionResult = {
  candidateTripIds: number[];
  incompleteDiscovery: boolean;
  discoveryReasons: string[];
};

/** Pointers on the load row from GET /loads (not a full membership history). */
export function loadRowTripPointerIds(load: Load): number[] {
  const ids: number[] = [];
  if (load.active_trip_id != null) ids.push(load.active_trip_id);
  if (load.open_planned_trip_id != null && load.open_planned_trip_id !== load.active_trip_id) {
    ids.push(load.open_planned_trip_id);
  }
  return ids;
};

/** @deprecated Use fetchLoadTripRelations — pointers only, not full history. */
export function tripIdsOnLoad(load: Load): number[] {
  return loadRowTripPointerIds(load);
}

export function relationsFromTripDetailForLoad(loadId: number, detail: TripDetail): LoadTripRelation[] {
  const rows: LoadTripRelation[] = [];
  for (const m of detail.member_loads ?? []) {
    if (m.load_id !== loadId) continue;
    const open = isOpenTripMembership(m);
    rows.push({
      tripId: detail.id,
      tripNumber: detail.trip_number,
      tripStatus: detail.status,
      membershipScope: open ? "open" : "historical",
      statusWithinTrip: m.status_within_trip ?? "—",
      completedAt: m.completed_at ?? null,
      removedAt: m.removed_at ?? null,
    });
  }
  return rows;
}

export function buildDiscoveryNote(reasons: string[]): string {
  const unique = [...new Set(reasons.map((r) => r.trim()).filter(Boolean))];
  if (unique.length === 0) return "";
  return `${LOAD_TRIP_DISCOVERY_LIMITATION} ${unique.join(" ")}`;
}

export function mergeLoadTripRelations(
  relationLists: LoadTripRelation[],
  opts: { incompleteDiscovery: boolean; discoveryNote?: string },
): LoadTripRelationsResult {
  const byTrip = new Map<number, LoadTripRelation>();
  for (const r of relationLists) {
    const prev = byTrip.get(r.tripId);
    if (!prev) {
      byTrip.set(r.tripId, r);
      continue;
    }
    if (r.membershipScope === "open" && prev.membershipScope === "historical") {
      byTrip.set(r.tripId, r);
    }
  }
  const open: LoadTripRelation[] = [];
  const historical: LoadTripRelation[] = [];
  for (const r of byTrip.values()) {
    if (r.membershipScope === "open") open.push(r);
    else historical.push(r);
  }
  open.sort((a, b) => a.tripId - b.tripId);
  historical.sort((a, b) => a.tripId - b.tripId);
  return {
    open,
    historical,
    incompleteDiscovery: opts.incompleteDiscovery,
    discoveryNote: opts.incompleteDiscovery ? opts.discoveryNote ?? LOAD_TRIP_DISCOVERY_LIMITATION : "",
  };
}

/**
 * Walk listTrips pages until all rows fetched, a page fails, or maxPages safety cap.
 * Candidate ids still require getTrip().member_loads validation — search hits are not proof of association.
 */
export async function collectTripIdsFromPaginatedSearch(
  load: Load,
  searchKey: string,
  listTripsFn: LoadTripRelationsApi["listTrips"],
  opts: TripSearchCollectionOptions = {},
): Promise<TripSearchCollectionResult> {
  const pageSize = opts.pageSize ?? TRIP_SEARCH_PAGE_SIZE;
  const maxPages = opts.maxPages ?? TRIP_SEARCH_MAX_PAGES;
  const ids = new Set<number>(loadRowTripPointerIds(load));
  const discoveryReasons: string[] = [];
  let incompleteDiscovery = false;
  let page = 1;
  let accumulated = 0;
  let total = 0;

  while (page <= maxPages) {
    let res: { items: TripListItem[]; page: number; size: number; total: number };
    try {
      res = await listTripsFn({ search: searchKey, page, size: pageSize });
    } catch {
      incompleteDiscovery = true;
      discoveryReasons.push(`Trip search failed on page ${page}; membership list may be incomplete.`);
      break;
    }
    total = res.total;
    for (const t of res.items) ids.add(t.id);
    accumulated += res.items.length;

    if (res.items.length === 0 || accumulated >= total) break;
    page += 1;
  }

  if (total > 0 && accumulated < total) {
    incompleteDiscovery = true;
    if (page >= maxPages) {
      discoveryReasons.push(
        `Trip search stopped after ${maxPages} pages (safety limit); API reports ${total} matching trips.`,
      );
    } else if (!discoveryReasons.some((r) => r.includes("failed"))) {
      discoveryReasons.push(`Trip search retrieved ${accumulated} of ${total} matching trips.`);
    }
  }

  return {
    candidateTripIds: [...ids],
    incompleteDiscovery,
    discoveryReasons,
  };
}

/** @deprecated Single-page helper; use collectTripIdsFromPaginatedSearch. */
export function candidateTripIdsFromSearch(load: Load, searchPage: { items: TripListItem[]; total: number; size: number }): {
  ids: number[];
  incompleteDiscovery: boolean;
} {
  const ids = new Set<number>(loadRowTripPointerIds(load));
  for (const t of searchPage.items) ids.add(t.id);
  const incompleteDiscovery = searchPage.total > searchPage.items.length || searchPage.items.length >= searchPage.size;
  return { ids: [...ids], incompleteDiscovery };
}

export async function fetchLoadTripRelations(
  load: Load,
  api: LoadTripRelationsApi = { listTrips, getTrip },
  searchOpts: TripSearchCollectionOptions = {},
): Promise<LoadTripRelationsResult> {
  const searchKey = (load.load_number ?? "").trim() || String(load.id);
  const search = await collectTripIdsFromPaginatedSearch(load, searchKey, api.listTrips, searchOpts);
  const discoveryReasons = [...search.discoveryReasons];
  let incompleteDiscovery = search.incompleteDiscovery;

  const merged: LoadTripRelation[] = [];
  for (const tripId of search.candidateTripIds) {
    try {
      const detail = await api.getTrip(tripId);
      merged.push(...relationsFromTripDetailForLoad(load.id, detail));
    } catch {
      incompleteDiscovery = true;
      discoveryReasons.push(`Could not load trip ${tripId} for membership validation.`);
    }
  }

  return mergeLoadTripRelations(merged, {
    incompleteDiscovery,
    discoveryNote: incompleteDiscovery ? buildDiscoveryNote(discoveryReasons) : "",
  });
}

export function allRelationsForDisplay(result: LoadTripRelationsResult | undefined): LoadTripRelation[] {
  if (!result) return [];
  return [...result.open, ...result.historical];
}
