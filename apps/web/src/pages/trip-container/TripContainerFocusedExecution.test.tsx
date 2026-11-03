import { act, type ReactNode } from "react";

(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import type { TripDetail, TripListItem } from "@/api";
import { TripContainerFocusedExecution } from "./TripContainerFocusedExecution";

let container: HTMLDivElement;
let root: Root;

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

function mount(ui: ReactNode) {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  act(() => {
    root.render(ui);
  });
}

const listItem = (overrides: Partial<TripListItem> = {}): TripListItem =>
  ({
    id: 9001,
    trip_number: "T-9001",
    status: "assigned",
    driver_id: 1,
    truck_id: 2,
    trailer_id: null,
    job_type: "freight",
    cancelled_at: null,
    member_load_count: 1,
    updated_at: new Date().toISOString(),
    ...overrides,
  }) as TripListItem;

const detail = (overrides: Partial<TripDetail> = {}): TripDetail =>
  ({
    id: 9001,
    trip_number: "T-9001",
    status: "assigned",
    driver_id: 1,
    truck_id: 2,
    trailer_id: null,
    job_type: "freight",
    cancelled_at: null,
    member_loads: [],
    ...overrides,
  }) as TripDetail;

describe("TripContainerFocusedExecution", () => {
  it("renders trip id and enables start when assigned", () => {
    mount(
      <MemoryRouter>
        <TripContainerFocusedExecution
          tripId={9001}
          listItem={listItem()}
          detail={detail()}
          detailLoading={false}
          detailError={null}
          onRetryDetail={() => {}}
          refreshTripDetail={() => {}}
          onRefreshList={() => {}}
          variant="v31"
          showMemberLoads={false}
        />
      </MemoryRouter>,
    );
    const el = container.querySelector('[data-testid="trip-container-focused-execution"]');
    expect(el?.getAttribute("data-trip-id")).toBe("9001");
    const start = container.querySelector('[data-testid="start-trip-button"]') as HTMLButtonElement | null;
    expect(start?.disabled).toBe(false);
  });

  it("disables start when trip is planned", () => {
    mount(
      <MemoryRouter>
        <TripContainerFocusedExecution
          tripId={9001}
          listItem={listItem({ status: "planned" })}
          detail={detail({ status: "planned" })}
          detailLoading={false}
          detailError={null}
          onRetryDetail={() => {}}
          refreshTripDetail={() => {}}
          onRefreshList={() => {}}
          variant="v31"
          showMemberLoads={false}
        />
      </MemoryRouter>,
    );
    const start = container.querySelector('[data-testid="start-trip-button"]') as HTMLButtonElement | null;
    expect(start?.disabled).toBe(true);
  });

  it("renders loading shell when tripId set but detail not loaded yet", () => {
    mount(
      <MemoryRouter>
        <TripContainerFocusedExecution
          tripId={9001}
          listItem={null}
          detail={null}
          detailLoading={false}
          detailError={null}
          onRetryDetail={() => {}}
          refreshTripDetail={() => {}}
          onRefreshList={() => {}}
          variant="v31"
          showMemberLoads
        />
      </MemoryRouter>,
    );
    const el = container.querySelector('[data-testid="trip-container-focused-execution"]');
    expect(el?.getAttribute("data-trip-id")).toBe("9001");
    expect(el?.getAttribute("data-loading")).toBe("true");
  });

  it("lists historical memberships separately from open members", () => {
    mount(
      <MemoryRouter>
        <TripContainerFocusedExecution
          tripId={42}
          listItem={listItem({ id: 42, status: "in_progress" })}
          detail={{
            ...detail({ status: "in_progress" }),
            id: 42,
            member_loads: [
              {
                trip_load_id: 1,
                load_id: 10,
                status_within_trip: "active",
                sequence_hint: 0,
                added_at: "2026-01-01T00:00:00Z",
                completed_at: null,
                removed_at: null,
                load_number: "L-10",
              },
              {
                trip_load_id: 2,
                load_id: 11,
                status_within_trip: "completed",
                sequence_hint: 1,
                added_at: "2026-01-01T00:00:00Z",
                completed_at: "2026-01-02T00:00:00Z",
                removed_at: null,
                load_number: "L-11",
              },
            ],
          }}
          detailLoading={false}
          detailError={null}
          onRetryDetail={() => {}}
          refreshTripDetail={() => {}}
          onRefreshList={() => {}}
          variant="v31"
          showMemberLoads
        />
      </MemoryRouter>,
    );
    expect(container.textContent).toContain("Open member loads (1)");
    expect(container.textContent).toContain("Historical membership (1)");
  });
});
