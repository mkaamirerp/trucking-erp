// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/api", () => ({
  listAuditEventsByEntity: vi.fn(async () => []),
  listApplicationEquipment: vi.fn(async () => []),
  findFleetDuplicates: vi.fn(async () => []),
  getFleetFileInfo: vi.fn(async () => null),
  getFleetStatusHistory: vi.fn(async () => []),
  listFleetPermits: vi.fn(async () => []),
  saveFleetPermits: vi.fn(async () => []),
  listTrucks: vi.fn(),
  listTerminals: vi.fn(async () => ({ items: [] })),
  listTrailers: vi.fn(),
  createTruck: vi.fn(),
  createTrailer: vi.fn(),
  updateTruck: vi.fn(),
  updateTrailer: vi.fn(),
  listLoads: vi.fn(async () => ({ items: [] })),
  listFleetOwnerCandidates: vi.fn(async () => []),
  listTruckAssetTypeSuggestions: vi.fn(async () => []),
  readRegistration: vi.fn(),
  uploadRegistrationDocument: vi.fn(),
}));
import * as api from "@/api";
import FleetPage from "./FleetPage";
import FleetUnitPage from "./FleetUnitPage";
import { FLEET_STATUS_OPTIONS, statusLabel } from "../lib/fleetForm";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const row = (id: number, unit: string, status: string) => ({ id, unit_number: unit, vin: `VIN${id}`, status });
const page = (items: unknown[]) => ({ items, page: 1, size: 200, total: items.length }) as never;

beforeEach(() => {
  vi.mocked(api.listTrucks).mockResolvedValue(page([row(1, "101", "active"), row(2, "202", "out_of_service"), row(3, "303", "retired")]));
  vi.mocked(api.listTrailers).mockResolvedValue(page([row(4, "T1", "in_shop")]));
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.clearAllMocks();
});

async function mount() {
  await act(async () => root.render(<MemoryRouter initialEntries={["/fleet"]}><Routes><Route path="/fleet" element={<FleetPage />} /><Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} /><Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} /></Routes></MemoryRouter>));
}
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
const byText = (sel: string, text: string) => [...host.querySelectorAll(sel)].find((e) => e.textContent?.includes(text)) ?? null;
function change(el: HTMLSelectElement, value: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!;
  act(() => {
    setter.call(el, value);
    el.dispatchEvent(new Event("change", { bubbles: true }));
  });
}
const labels = (sel: HTMLSelectElement | null) => [...(sel?.querySelectorAll("option") ?? [])].map((o) => o.textContent);

describe("status labels", () => {
  it("are the five, with Inactive gone", () => {
    expect(FLEET_STATUS_OPTIONS.map((o) => o.label)).toEqual(["Active", "Inactive", "In Shop", "Retired", "Sold"]);
    expect(FLEET_STATUS_OPTIONS.map((o) => o.value)).not.toContain("inactive");
    expect(statusLabel("out_of_service")).toBe("Inactive");
    expect(statusLabel(undefined)).toBe("Active");
  });
});

describe("Fleet list", () => {
  it("shows readable status badges and keeps retired units visible by default", async () => {
    await mount();
    expect(host.textContent).toContain("Inactive");
    expect(host.textContent).toContain("Retired");
    expect(host.textContent).toContain("303");
    expect(host.textContent).not.toContain("out_of_service");
  });

  it("status filter offers All plus the five and asks the server for the chosen status", async () => {
    await mount();
    const filter = host.querySelector("select[aria-label='Filter by status']") as HTMLSelectElement;
    expect(labels(filter)).toEqual(["All statuses", "Active", "Inactive", "In Shop", "Retired", "Sold"]);
    expect(vi.mocked(api.listTrucks).mock.calls.at(-1)![0]!.status).toBeUndefined();
    vi.mocked(api.listTrucks).mockResolvedValue(page([row(3, "303", "retired")]));
    change(filter, "retired");
    await act(async () => {});
    expect(vi.mocked(api.listTrucks).mock.calls.at(-1)![0]).toMatchObject({ status: ["retired"] });
    expect(vi.mocked(api.listTrailers).mock.calls.at(-1)![0]).toMatchObject({ status: ["retired"] });
    expect(host.textContent).toContain("303");
    expect(host.textContent).not.toContain("202");
    change(filter, "");
    await act(async () => {});
    expect(vi.mocked(api.listTrucks).mock.calls.at(-1)![0]!.status).toBeUndefined();
  });

  it("a filter with no results says No matches", async () => {
    await mount();
    vi.mocked(api.listTrucks).mockResolvedValue(page([]));
    change(host.querySelector("select[aria-label='Filter by status']") as HTMLSelectElement, "in_shop");
    await act(async () => {});
    expect(host.textContent).toContain("No matches.");
  });
});

describe("status dropdown on the forms", () => {
  const statusSelect = () => [...host.querySelectorAll("select")].find((s) => labels(s).includes("Inactive") && !labels(s).includes("All statuses")) ?? null;

  it("Add Truck and Add Trailer show the same five, default Active", async () => {
    await mount();
    click(byText("button", "+ Add Truck"));
    expect(labels(statusSelect())).toEqual(["Active", "Inactive", "In Shop", "Retired", "Sold"]);
    expect(statusSelect()!.value).toBe("active");
    click(byText("button", "Cancel"));
    click(byText("button", "Trailers"));
    click(byText("button", "+ Add Trailer"));
    expect(labels(statusSelect())).toEqual(["Active", "Inactive", "In Shop", "Retired", "Sold"]);
    expect(statusSelect()!.value).toBe("active");
  });
});

describe("unit number already used", () => {
  it("the server's field error is shown next to Unit #", async () => {
    const msg = "Unit number 101 is already used by a retired truck and cannot be reused.";
    vi.mocked(api.createTruck).mockRejectedValue(new Error(JSON.stringify({ detail: [{ loc: ["body", "unit_number"], msg, type: "value_error" }] })));
    await mount();
    click(byText("button", "+ Add Truck"));
    const set = (sel: string, v: string) => {
      const el = host.querySelector(sel) as HTMLInputElement | HTMLSelectElement;
      const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
      act(() => { Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, v); el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true })); });
    };
    set("form select", "company");
    set("input[placeholder='101']", "101");
    set("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    set("input[placeholder='2024']", "2021");
    set("input[placeholder='Freightliner']", "Volvo");
    set("input[placeholder='ABC 1234']", "AB 123");
    set("input[placeholder='ON']", "ON");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    const field = [...host.querySelectorAll("label")].find((l) => l.textContent?.startsWith("Unit #"))!.parentElement!;
    expect(field.textContent).toContain(msg);
  });
});
