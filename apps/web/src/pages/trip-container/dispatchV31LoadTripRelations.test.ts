import { describe, expect, it } from "vitest";
import type { Load, TripDetail, TripListItem } from "@/api";
import {
  candidateTripIdsFromSearch,
  collectTripIdsFromPaginatedSearch,
  fetchLoadTripRelations,
  mergeLoadTripRelations,
  relationsFromTripDetailForLoad,
  type LoadTripRelation,
} from "./dispatchV31LoadTripRelations";

function load(partial: Partial<Load> & { id: number }): Load {
  return {
    id: partial.id,
    load_number: partial.load_number ?? "L-100",
    status: partial.status ?? "ready",
    active_trip_id: partial.active_trip_id ?? null,
    open_planned_trip_id: partial.open_planned_trip_id ?? null,
    stops: partial.stops ?? [],
    ...partial,
  } as Load;
}

function tripDetail(id: number, members: TripDetail["member_loads"]): TripDetail {
  return {
    id,
    trip_number: `T-${id}`,
    status: id === 3 ? "completed" : "planned",
    job_type: "freight",
    tenant_id: 1,
    member_loads: members,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  } as TripDetail;
}

function member(loadId: number, open: boolean) {
  return {
    trip_load_id: loadId * 10,
    load_id: loadId,
    status_within_trip: open ? "active" : "completed",
    sequence_hint: 0,
    added_at: "2026-01-01T00:00:00Z",
    completed_at: open ? null : "2026-01-02T00:00:00Z",
    removed_at: null,
    load_number: "X",
  };
}

describe("dispatchV31LoadTripRelations", () => {
  it("classifies open vs historical membership on same load", () => {
    const detail = tripDetail(10, [
      {
        trip_load_id: 1,
        load_id: 5,
        status_within_trip: "active",
        sequence_hint: 0,
        added_at: "2026-01-01T00:00:00Z",
        completed_at: null,
        removed_at: null,
        load_number: "L-5",
      },
      {
        trip_load_id: 2,
        load_id: 99,
        status_within_trip: "completed",
        sequence_hint: 0,
        added_at: "2026-01-01T00:00:00Z",
        completed_at: "2026-01-02T00:00:00Z",
        removed_at: null,
        load_number: "L-99",
      },
    ]);
    const rows = relationsFromTripDetailForLoad(5, detail);
    expect(rows).toHaveLength(1);
    expect(rows[0].membershipScope).toBe("open");
  });

  it("merges three trips for one load including historical", () => {
    const lists: LoadTripRelation[] = [
      { tripId: 1, tripNumber: "T-1", tripStatus: "planned", membershipScope: "open", statusWithinTrip: "planned", completedAt: null, removedAt: null },
      { tripId: 2, tripNumber: "T-2", tripStatus: "completed", membershipScope: "historical", statusWithinTrip: "completed", completedAt: "x", removedAt: null },
      { tripId: 3, tripNumber: "T-3", tripStatus: "cancelled", membershipScope: "historical", statusWithinTrip: "removed", completedAt: null, removedAt: "y" },
    ];
    const merged = mergeLoadTripRelations(lists, { incompleteDiscovery: false });
    expect(merged.open).toHaveLength(1);
    expect(merged.historical).toHaveLength(2);
  });

  it("fetchLoadTripRelations uses listTrips search plus getTrip membership rows", async () => {
    const l = load({ id: 5, load_number: "MULTI-5", active_trip_id: 1, open_planned_trip_id: 2 });
    const tripStore: Record<number, TripDetail> = {
      1: tripDetail(1, [member(5, true)]),
      2: tripDetail(2, [member(5, true)]),
      3: tripDetail(3, [member(5, false)]),
    };
    const result = await fetchLoadTripRelations(l, {
      listTrips: async ({ page }) => ({
        items: page === 1 ? ([{ id: 3, trip_number: "T-3" } as TripListItem]) : [],
        page: page ?? 1,
        size: 100,
        total: 1,
      }),
      getTrip: async (id) => tripStore[id] ?? tripDetail(id, []),
    });
    expect(result.open.map((r) => r.tripId).sort()).toEqual([1, 2]);
    expect(result.historical.map((r) => r.tripId)).toEqual([3]);
    expect(result.incompleteDiscovery).toBe(false);
  });

  it("collects page 2 search candidates and validates on member_loads", async () => {
    const l = load({ id: 7, load_number: "PAGE-7" });
    const calls: number[] = [];
    const result = await fetchLoadTripRelations(
      l,
      {
        listTrips: async ({ page, size }) => {
          calls.push(page ?? 1);
          if (page === 1) {
            return {
              items: [{ id: 20, trip_number: "T-20" } as TripListItem],
              page: 1,
              size: size ?? 10,
              total: 2,
            };
          }
          return {
            items: [{ id: 21, trip_number: "T-21" } as TripListItem],
            page: 2,
            size: size ?? 10,
            total: 2,
          };
        },
        getTrip: async (id) =>
          tripDetail(id, id === 21 ? [member(7, false)] : id === 20 ? [] : []),
      },
      { pageSize: 1, maxPages: 5 },
    );
    expect(calls).toEqual([1, 2]);
    expect(result.historical.map((r) => r.tripId)).toEqual([21]);
    expect(result.open).toHaveLength(0);
    expect(result.incompleteDiscovery).toBe(false);
  });

  it("dedupes duplicate trip ids across pages", async () => {
    const l = load({ id: 8, load_number: "DUP" });
    let getTripCalls = 0;
    await fetchLoadTripRelations(
      l,
      {
        listTrips: async ({ page }) => ({
          items: [{ id: 30, trip_number: "T-30" } as TripListItem],
          page: page ?? 1,
          size: 10,
          total: 20,
        }),
        getTrip: async (id) => {
          getTripCalls += 1;
          return tripDetail(id, [member(8, true)]);
        },
      },
      { pageSize: 10, maxPages: 3 },
    );
    expect(getTripCalls).toBe(1);
  });

  it("marks incomplete when a search page fails", async () => {
    const l = load({ id: 9, load_number: "FAIL" });
    const result = await fetchLoadTripRelations(
      l,
      {
        listTrips: async ({ page }) => {
          if (page === 2) throw new Error("network");
          return { items: [{ id: 40 } as TripListItem], page: 1, size: 1, total: 3 };
        },
        getTrip: async (id) => tripDetail(id, [member(9, true)]),
      },
      { pageSize: 1, maxPages: 5 },
    );
    expect(result.incompleteDiscovery).toBe(true);
    expect(result.discoveryNote).toContain("page 2");
    expect(result.open.some((r) => r.tripId === 40)).toBe(true);
  });

  it("marks incomplete when safety maxPages prevents full search", async () => {
    const l = load({ id: 10, load_number: "CAP" });
    const collected = await collectTripIdsFromPaginatedSearch(
      l,
      "CAP",
      async ({ page }) => ({
        items: [{ id: 100 + (page ?? 1), trip_number: "x" } as TripListItem],
        page: page ?? 1,
        size: 1,
        total: 5,
      }),
      { pageSize: 1, maxPages: 2 },
    );
    expect(collected.incompleteDiscovery).toBe(true);
    expect(collected.discoveryReasons.join(" ")).toMatch(/safety limit/i);
    expect(collected.candidateTripIds).toContain(101);
    expect(collected.candidateTripIds).toContain(102);
    expect(collected.candidateTripIds).not.toContain(105);
  });

  it("marks incomplete when getTrip fails for a candidate", async () => {
    const l = load({ id: 11, load_number: "GT" });
    const result = await fetchLoadTripRelations(l, {
      listTrips: async () => ({
        items: [{ id: 50 }, { id: 51 }] as TripListItem[],
        page: 1,
        size: 100,
        total: 2,
      }),
      getTrip: async (id) => {
        if (id === 51) throw new Error("404");
        return tripDetail(id, [member(11, true)]);
      },
    });
    expect(result.incompleteDiscovery).toBe(true);
    expect(result.discoveryNote).toContain("trip 51");
    expect(result.open.map((r) => r.tripId)).toEqual([50]);
  });

  it("flags incomplete discovery when single-page helper truncates", () => {
    const l = load({ id: 1, load_number: "X" });
    const { incompleteDiscovery } = candidateTripIdsFromSearch(l, {
      items: [{ id: 9 } as TripListItem],
      total: 50,
      size: 10,
    });
    expect(incompleteDiscovery).toBe(true);
  });

  it("multi-load trip detail yields one relation per load id", () => {
    const detail = tripDetail(100, [
      {
        trip_load_id: 1,
        load_id: 10,
        status_within_trip: "active",
        sequence_hint: 0,
        added_at: "2026-01-01T00:00:00Z",
        completed_at: null,
        removed_at: null,
        load_number: "A",
      },
      {
        trip_load_id: 2,
        load_id: 11,
        status_within_trip: "active",
        sequence_hint: 1,
        added_at: "2026-01-01T00:00:00Z",
        completed_at: null,
        removed_at: null,
        load_number: "B",
      },
    ]);
    expect(relationsFromTripDetailForLoad(10, detail)).toHaveLength(1);
    expect(relationsFromTripDetailForLoad(11, detail)).toHaveLength(1);
  });
});
