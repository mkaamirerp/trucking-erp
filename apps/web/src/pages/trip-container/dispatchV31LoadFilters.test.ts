import { describe, expect, it } from "vitest";
import type { Load } from "@/api";
import {
  dispatchV31FilterKeyForLoad,
  loadMatchesDispatchV31Filter,
  tripIdsOnLoad,
} from "./dispatchV31LoadFilters";

function load(partial: Partial<Load> & { id: number }): Load {
  return {
    id: partial.id,
    load_number: partial.load_number ?? "L-1",
    status: partial.status ?? "ready",
    active_trip_id: partial.active_trip_id ?? null,
    open_planned_trip_id: partial.open_planned_trip_id ?? null,
    stops: partial.stops ?? [],
    ...partial,
  } as Load;
}

describe("dispatchV31LoadFilters", () => {
  it("maps ready load to unassigned filter", () => {
    const l = load({ id: 1, status: "ready" });
    expect(dispatchV31FilterKeyForLoad(l)).toBe("unassigned");
    expect(loadMatchesDispatchV31Filter(l, "unassigned")).toBe(true);
  });

  it("collects trip ids without duplication", () => {
    const l = load({ id: 2, active_trip_id: 10, open_planned_trip_id: 10 });
    expect(tripIdsOnLoad(l)).toEqual([10]);
    const l2 = load({ id: 3, active_trip_id: 10, open_planned_trip_id: 11 });
    expect(tripIdsOnLoad(l2)).toEqual([10, 11]);
  });
});
