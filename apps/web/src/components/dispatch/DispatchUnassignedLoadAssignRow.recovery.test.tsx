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
    driver_id: 1,
    trailer_id: 3,
  }),
}));

import { createTripForLoadAssignment, updateTripAssignment } from "@/api";

let container: HTMLDivElement;
let root: Root;

const row: UnassignedLoadQueueRow = {
  kind: "unassigned_load",
  id: 9001,
  loadNumber: "LD-9001",
  brokerReference: "BR-1",
  pickupLabel: "Nov 15",
  origin: "Austin, TX",
  destination: "Dallas, TX",
  href: "/loads/9001",
  badge: "Unassigned",
};

const drivers: Driver[] = [{ id: 1, first_name: "Sam", last_name: "R", is_active: true }];
const trucks: Truck[] = [{ id: 2, unit_number: "T-2", status: "active" } as Truck];
const trailers: Trailer[] = [{ id: 3, unit_number: "R-3", status: "active" } as Trailer];

function Harness({ inUnassignedQueue = true }: { inUnassignedQueue?: boolean }) {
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
        inUnassignedQueue={inUnassignedQueue}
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

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

describe("DispatchUnassignedLoadAssignRow recovery persistence", () => {
  it("keeps recovery across collapse and reopen; retries assignment without a second POST", async () => {
    vi.mocked(createTripForLoadAssignment).mockRejectedValue(
      new TripAssignmentPartialError(501, "IKL10099", new Error("assignment failed")),
    );
    vi.mocked(updateTripAssignment).mockResolvedValue({
      id: 501,
      trip_number: "IKL10099",
      driver_id: 1,
      truck_id: 2,
      trailer_id: 3,
    } as Awaited<ReturnType<typeof updateTripAssignment>>);

    mount(<Harness />);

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

    expect(container.querySelector('[data-testid="dispatch-home-partial-trip-recovery"]')).not.toBeNull();
    expect(createTripForLoadAssignment).toHaveBeenCalledTimes(1);

    await act(async () => {
      (container.querySelector('[data-testid="unassigned-load-assign-toggle-9001"]') as HTMLButtonElement).click();
    });
    expect(container.querySelector('[data-testid="dispatch-home-partial-trip-recovery"]')).toBeNull();

    await act(async () => {
      (container.querySelector('[data-testid="unassigned-load-assign-toggle-9001"]') as HTMLButtonElement).click();
    });

    expect(container.querySelector('[data-testid="dispatch-home-partial-trip-recovery"]')).not.toBeNull();
    expect(
      (container.querySelector('[data-testid="dispatch-home-assign-create-trip"]') as HTMLButtonElement).textContent,
    ).toContain("Save assignment on trip");
    expect(
      container.querySelector('[data-testid="dispatch-home-open-partial-trip"]'),
    ).not.toBeNull();

    await act(async () => {
      (container.querySelector('[data-testid="dispatch-home-assign-create-trip"]') as HTMLButtonElement).click();
      await Promise.resolve();
    });

    expect(createTripForLoadAssignment).toHaveBeenCalledTimes(1);
    expect(updateTripAssignment).toHaveBeenCalledTimes(1);
    expect(updateTripAssignment).toHaveBeenCalledWith(501, {
      driver_id: 1,
      truck_id: 2,
      trailer_id: 3,
    });
  });

  it("clears recovery when load is no longer in the unassigned queue", async () => {
    vi.mocked(createTripForLoadAssignment).mockRejectedValue(
      new TripAssignmentPartialError(502, "IKL10100", new Error("assignment failed")),
    );

    function ToggleQueue() {
      const [inQueue, setInQueue] = useState(true);
      const [expanded, setExpanded] = useState(true);
      return (
        <>
          <button type="button" data-testid="leave-queue" onClick={() => setInQueue(false)}>
            leave
          </button>
          <MemoryRouter>
            <DispatchUnassignedLoadAssignRow
              row={row}
              expanded={expanded}
              onToggleExpand={() => setExpanded((v) => !v)}
              drivers={drivers}
              trucks={trucks}
              trailers={trailers}
              onAssigned={() => undefined}
              inUnassignedQueue={inQueue}
            />
          </MemoryRouter>
        </>
      );
    }

    mount(<ToggleQueue />);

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
    expect(container.querySelector('[data-testid="dispatch-home-partial-trip-recovery"]')).not.toBeNull();

    await act(async () => {
      (container.querySelector('[data-testid="leave-queue"]') as HTMLButtonElement).click();
    });
    await act(async () => {
      (container.querySelector('[data-testid="unassigned-load-assign-toggle-9001"]') as HTMLButtonElement).click();
    });
    expect(container.querySelector('[data-testid="dispatch-home-partial-trip-recovery"]')).toBeNull();
    const assignBtn = container.querySelector(
      '[data-testid="dispatch-home-assign-create-trip"]',
    ) as HTMLButtonElement | null;
    expect(assignBtn).not.toBeNull();
    expect(assignBtn!.textContent).toContain("Assign & Create Trip");
  });
});
