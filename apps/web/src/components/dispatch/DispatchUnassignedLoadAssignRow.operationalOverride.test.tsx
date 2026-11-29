import { act, type ReactNode, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Driver, Trailer, Truck } from "@/api";
import { TripAssignmentPartialError } from "@/dispatch/dispatchHomeAssignTrip";
import type { UnassignedLoadQueueRow } from "@/hooks/useDispatchHomeDashboard";
import DispatchUnassignedLoadAssignRow from "./DispatchUnassignedLoadAssignRow";

(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const navigate = vi.fn();

vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react-router-dom")>();
  return {
    ...actual,
    useNavigate: () => navigate,
  };
});

vi.mock("@/api", () => ({
  createTripForLoadAssignment: vi.fn(),
  updateTripAssignment: vi.fn(),
  getDriverAssignmentHints: vi.fn().mockResolvedValue({
    warnings: [],
    truck_id: 2,
    trailer_id: 3,
  }),
  getTruckAssignmentHints: vi.fn().mockResolvedValue({
    warnings: [],
    person_id: 1,
    trailer_id: 3,
  }),
}));

import { createTripForLoadAssignment, updateTripAssignment } from "@/api";

let container: HTMLDivElement;
let root: Root;

const row: UnassignedLoadQueueRow = {
  kind: "unassigned_load",
  id: 9002,
  loadNumber: "LD-9002",
  brokerReference: "BR-2",
  pickupLabel: "Nov 16",
  origin: "Houston, TX",
  destination: "San Antonio, TX",
  href: "/loads/9002",
  badge: "Unassigned",
};

const drivers: Driver[] = [{ id: 1, person_id: 1, first_name: "Sam", last_name: "R", is_active: true }];
const trucks: Truck[] = [{ id: 2, unit_number: "T-2", status: "active" } as Truck];
const trailers: Trailer[] = [{ id: 3, unit_number: "R-3", status: "active" } as Trailer];

function operational409Body(conflictKey: string) {
  return {
    detail: "Trailer is already on another trip",
    code: "TRIP_TRAILER_PEER_ASSIGNMENT",
    override_eligible: true,
    conflicts: [
      {
        conflict_key: conflictKey,
        code: "TRIP_TRAILER_PEER_ASSIGNMENT",
        message: "Trailer is already on trip IKL20001 (assigned).",
        resource: "trailer",
        resource_id: 3,
        peer_trip_id: 88,
        peer_trip_number: "IKL20001",
      },
    ],
  };
}

function http409Error(detailBody: Record<string, unknown>) {
  const err = new Error(JSON.stringify({ detail: detailBody }));
  (err as Error & { status?: number }).status = 409;
  return err;
}

function Harness() {
  const [expanded, setExpanded] = useState(true);
  return (
    <MemoryRouter>
      <DispatchUnassignedLoadAssignRow
        row={row}
        expanded={expanded}
        onToggleExpand={() => setExpanded((v) => !v)}
        drivers={drivers}
        trucks={trucks}
        trailers={trailers}
        onAssigned={() => undefined}
      />
    </MemoryRouter>
  );
}

function mount(node: ReactNode) {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  act(() => {
    root.render(node);
  });
}

async function fillAssignmentAndSubmit() {
  act(() => {
    (container.querySelector('[data-testid="dispatch-home-driver-select"]') as HTMLSelectElement).value =
      "1";
    container.querySelector('[data-testid="dispatch-home-driver-select"]')?.dispatchEvent(
      new Event("change", { bubbles: true }),
    );
  });
  await act(async () => {
    await Promise.resolve();
  });
  act(() => {
    (container.querySelector('[data-testid="dispatch-home-truck-select"]') as HTMLSelectElement).value = "2";
    (container.querySelector('[data-testid="dispatch-home-trailer-select"]') as HTMLSelectElement).value =
      "3";
  });
  await act(async () => {
    (container.querySelector('[data-testid="dispatch-home-assign-create-trip"]') as HTMLButtonElement).click();
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

describe("DispatchUnassignedLoadAssignRow operational override after partial create", () => {
  it("shows override dialog, retries PUT on same trip, never POSTs twice", async () => {
    const conflictKey = "TRIP_TRAILER_PEER_ASSIGNMENT:trip_id=601|peer_id=88";
    vi.mocked(createTripForLoadAssignment).mockRejectedValue(
      new TripAssignmentPartialError(
        601,
        "IKL20099",
        http409Error(operational409Body(conflictKey)),
      ),
    );
    vi.mocked(updateTripAssignment).mockResolvedValue({
      id: 601,
      trip_number: "IKL20099",
      person_id: 1,
      truck_id: 2,
      trailer_id: 3,
    } as Awaited<ReturnType<typeof updateTripAssignment>>);

    mount(<Harness />);
    await fillAssignmentAndSubmit();

    expect(createTripForLoadAssignment).toHaveBeenCalledTimes(1);
    expect(container.querySelector('[data-testid="dispatcher-operational-conflict-dialog"]')).not.toBeNull();
    expect(container.querySelector('[data-testid="dispatch-home-partial-trip-recovery"]')).not.toBeNull();
    expect(
      container.querySelector('[data-testid="dispatch-home-open-partial-trip"]'),
    ).not.toBeNull();

    const reason = container.querySelector(
      "#dispatcher-operational-override-reason",
    ) as HTMLTextAreaElement;
    act(() => {
      reason.value = "Approved sequential trailer use";
      reason.dispatchEvent(new Event("input", { bubbles: true }));
    });

    await act(async () => {
      (
        container.querySelector('[data-testid="dispatcher-operational-proceed"]') as HTMLButtonElement
      ).click();
      await Promise.resolve();
    });

    expect(createTripForLoadAssignment).toHaveBeenCalledTimes(1);
    expect(updateTripAssignment).toHaveBeenCalledTimes(1);
    expect(updateTripAssignment).toHaveBeenCalledWith(601, {
      person_id: 1,
      truck_id: 2,
      trailer_id: 3,
      dispatcher_operational_override: {
        reason: "Approved sequential trailer use",
        conflict_keys: [conflictKey],
      },
    });
    expect(container.querySelector('[data-testid="dispatcher-operational-conflict-dialog"]')).toBeNull();
    expect(navigate).toHaveBeenCalled();
  });

  it("refreshes dialog on OPERATIONAL_OVERRIDE_STALE", async () => {
    const staleKey = "TRIP_TRAILER_PEER_ASSIGNMENT:trip_id=602|peer_id=88";
    const freshKey = "TRIP_TRAILER_PEER_ASSIGNMENT:trip_id=602|peer_id=99";
    vi.mocked(createTripForLoadAssignment).mockRejectedValue(
      new TripAssignmentPartialError(602, "IKL20100", http409Error(operational409Body(staleKey))),
    );
    vi.mocked(updateTripAssignment)
      .mockRejectedValueOnce(
        http409Error({
          detail: "Operational conflict changed since confirmation; review and try again",
          code: "OPERATIONAL_OVERRIDE_STALE",
          override_eligible: true,
          conflicts: [
            {
              conflict_key: freshKey,
              code: "TRIP_TRAILER_PEER_ASSIGNMENT",
              message: "Trailer is already on trip IKL20002 (assigned).",
              resource: "trailer",
              resource_id: 3,
              peer_trip_id: 99,
              peer_trip_number: "IKL20002",
            },
          ],
        }),
      )
      .mockResolvedValueOnce({
        id: 602,
        trip_number: "IKL20100",
      } as Awaited<ReturnType<typeof updateTripAssignment>>);

    mount(<Harness />);
    await fillAssignmentAndSubmit();

    const reason = container.querySelector(
      "#dispatcher-operational-override-reason",
    ) as HTMLTextAreaElement;
    act(() => {
      reason.value = "First attempt";
      reason.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => {
      (
        container.querySelector('[data-testid="dispatcher-operational-proceed"]') as HTMLButtonElement
      ).click();
      await Promise.resolve();
    });

    expect(container.querySelector('[data-testid="dispatcher-operational-conflict-dialog"]')).not.toBeNull();
    expect(container.textContent).toContain("IKL20002");

    act(() => {
      reason.value = "Second attempt after refresh";
      reason.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => {
      (
        container.querySelector('[data-testid="dispatcher-operational-proceed"]') as HTMLButtonElement
      ).click();
      await Promise.resolve();
    });

    expect(createTripForLoadAssignment).toHaveBeenCalledTimes(1);
    expect(updateTripAssignment).toHaveBeenCalledTimes(2);
    expect(updateTripAssignment).toHaveBeenLastCalledWith(602, {
      person_id: 1,
      truck_id: 2,
      trailer_id: 3,
      dispatcher_operational_override: {
        reason: "Second attempt after refresh",
        conflict_keys: [freshKey],
      },
    });
  });
});
