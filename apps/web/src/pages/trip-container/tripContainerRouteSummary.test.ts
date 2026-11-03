import { describe, expect, it } from "vitest";
import type { TripDetail, TripListItem } from "@/api";
import { routeSummaryFromDetail, routeSummaryLine } from "./TripContainerFocusedExecution";

describe("tripContainer route summary helpers (legacy + v31)", () => {
  it("routeSummaryLine uses movement route for operational trips", () => {
    const line = routeSummaryLine({
      id: 1,
      trip_number: "T-1",
      status: "assigned",
      job_type: "yard_move",
      movement_origin: "Yard A",
      movement_destination: "Terminal B",
    } as TripListItem);
    expect(line).toContain("Yard A");
  });

  it("routeSummaryFromDetail uses member stop route when no movement fields", () => {
    const detail = {
      id: 2,
      trip_number: "T-2",
      status: "assigned",
      job_type: "freight",
      member_loads: [
        {
          trip_load_id: 1,
          load_id: 10,
          load_number: "L-10",
          status_within_trip: "active",
          stop_route_summary: "Boston → NYC",
        },
      ],
    } as TripDetail;
    expect(routeSummaryFromDetail(detail)).toBe("Boston → NYC");
  });
});
