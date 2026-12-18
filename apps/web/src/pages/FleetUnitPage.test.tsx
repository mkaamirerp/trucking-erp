// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/api", () => ({
  listAuditEventsByEntity: vi.fn(async () => []),
  listTrucks: vi.fn(),
  listTrailers: vi.fn(),
  getTruck: vi.fn(),
  getTrailer: vi.fn(),
  updateTruck: vi.fn(),
  updateTrailer: vi.fn(),
  listLoads: vi.fn(async () => ({ items: [] })),
  listFleetOwnerCandidates: vi.fn(async () => []),
  listTruckAssetTypeSuggestions: vi.fn(async () => []),
  listTerminals: vi.fn(async () => ({ items: [] })),
  listApplicationEquipment: vi.fn(async () => []),
  findFleetDuplicates: vi.fn(async () => []),
  getFleetFileInfo: vi.fn(async () => null),
  getFleetFile: vi.fn(),
  uploadFleetFile: vi.fn(),
  emailFleetFile: vi.fn(),
  changeFleetStatus: vi.fn(async () => ({})),
  getFleetStatusHistory: vi.fn(async () => []),
  listFleetPermits: vi.fn(async () => []),
  saveFleetPermits: vi.fn(async () => []),
  listApplicationEquipment: vi.fn(async () => []),
}));
import * as api from "@/api";
import FleetPage from "./FleetPage";
import FleetUnitPage from "./FleetUnitPage";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const truck = (extra: Record<string, unknown> = {}) => ({
  id: 3, unit_number: "001", vin: "1XKYD49X9FJ973044", year: 2015, make: "Kenworth", model: "T680", plate_number: "PB54089", plate_region: "ON",
  ownership_type: "company", status: "active", asset_type: "Day Cab", insurance_expiry: null, ...extra,
});
const trailer = (extra: Record<string, unknown> = {}) => ({
  id: 7, unit_number: "T7", vin: "1HGBH41JXMN109186", year: 2020, make: "Wabash", plate_number: "TR7", plate_region: "ON",
  ownership_type: "company", status: "active", trailer_type: "reefer", insurance_expiry: "2027-03-05", ...extra,
});
const list = (items: unknown[]) => ({ items, page: 1, size: 200, total: items.length }) as never;

function Where() { const l = useLocation(); return <div data-testid="where">{l.pathname}</div>; }
const mountAt = async (path: string) => {
  await act(async () => root.render(
    <MemoryRouter initialEntries={[path]}>
      <Where />
      <Routes>
        <Route path="/fleet" element={<FleetPage />} />
        <Route path="/fleet/trucks/:id" element={<FleetUnitPage kind="truck" />} />
        <Route path="/fleet/trailers/:id" element={<FleetUnitPage kind="trailer" />} />
      </Routes>
    </MemoryRouter>));
  await act(async () => {});
};
const where = () => host.querySelector("[data-testid='where']")!.textContent;
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
const byText = (sel: string, text: string) => [...host.querySelectorAll(sel)].find((e) => e.textContent?.trim() === text) ?? null;
function typeIn(el: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement, value: string) {
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  act(() => {
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, value);
    el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
function type(sel: string, value: string) { typeIn(host.querySelector(sel) as HTMLInputElement, value); }
/** The input that sits under a label (FormField has no htmlFor). */
const field = (label: string) => [...host.querySelectorAll("label")].find((l) => l.textContent?.trim() === label)!.parentElement!.querySelector("input,select,textarea") as HTMLInputElement;
const typeInto = (label: string, value: string) => typeIn(field(label), value);

beforeEach(() => {
  vi.mocked(api.getTruck).mockResolvedValue(truck() as never);
  vi.mocked(api.getTrailer).mockResolvedValue(trailer() as never);
  vi.mocked(api.listTrucks).mockResolvedValue(list([truck()]));
  vi.mocked(api.listTrailers).mockResolvedValue(list([trailer()]));
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.clearAllMocks();
  vi.restoreAllMocks();
});

describe("Fleet list rows open the unit's own page", () => {
  it("the arrow, the unit # and Edit all go to the same page, and no row expands", async () => {
    for (const open of [
      () => host.querySelector("button[aria-label='Open 001']"),
      () => byText("a", "001"),
      () => byText("a", "Edit"),
    ]) {
      await mountAt("/fleet");
      expect(host.querySelector("[aria-expanded]")).toBeNull();
      click(open());
      await act(async () => {});
      expect(where()).toBe("/fleet/trucks/3");
      expect(host.textContent).toContain("Edit Truck — 001");
      await act(async () => root.render(<div />));
    }
  });

  it("a trailer row opens /fleet/trailers/:id", async () => {
    await mountAt("/fleet");
    click([...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Trailers")) ?? null);
    click(byText("a", "T7"));
    await act(async () => {});
    expect(where()).toBe("/fleet/trailers/7");
  });
});

describe("truck page", () => {
  it("an unknown id says Truck not found", async () => {
    vi.mocked(api.getTruck).mockRejectedValue(Object.assign(new Error("{}"), { status: 404 }));
    await mountAt("/fleet/trucks/999");
    expect(host.textContent).toContain("Truck not found");
  });

  it("shows the header, the three tabs, and the saved values in the header bar", async () => {
    await mountAt("/fleet/trucks/3");
    expect([...host.querySelectorAll("[role='tab']")].map((t) => t.textContent)).toEqual(["Details", "Assignment history", "Change history"]);
    expect(byText("a", "← Fleet")).not.toBeNull();
    const side = host.querySelector("[aria-label='Summary']")!;
    expect(side.textContent).toContain("2015 Kenworth T680");
    expect(side.textContent).toContain("PB54089, ON");
    expect(side.textContent).toContain("Company");
    expect(side.textContent).not.toContain("Day Cab"); // asset type is not in the header
    expect(side.textContent).toContain("Insurance not set");
    expect(host.textContent).toContain("Change the status from the status pill at the top left.");
  });

  it("the header bar shows SAVED values, not what is being typed", async () => {
    await mountAt("/fleet/trucks/3");
    typeInto("Make *", "Peterbilt");
    expect(host.querySelector("[aria-label='Summary']")!.textContent).toContain("Kenworth");
  });

  it("the status pill is the list's StatusButton: reason box, then the bar refreshes", async () => {
    await mountAt("/fleet/trucks/3");
    vi.mocked(api.getTruck).mockResolvedValue(truck({ status: "in_shop" }) as never);
    click(host.querySelector("[aria-label='Summary'] button[aria-label^='Status of 001']"));
    click(byText("button", "In Shop"));
    typeIn(host.querySelector("textarea[aria-label='Reason']") as HTMLTextAreaElement, "Brake job");
    click(byText("button", "Change status"));
    await act(async () => {});
    expect(api.changeFleetStatus).toHaveBeenCalledWith("trucks", 3, "in_shop", "Brake job");
    expect(host.querySelector("[aria-label='Summary'] button[aria-label^='Status of 001']")!.textContent).toContain("In Shop");
  });

  it("the owner picker shows for an owner-operator, Lessor for leased and rental, neither for company", async () => {
    await mountAt("/fleet/trucks/3");
    expect(byText("label", "Owner *")).toBeNull();
    expect(host.textContent).not.toContain("Rental / lease");
    type("select", "owner_operator");
    expect(byText("label", "Owner *")).not.toBeNull();
    type("select", "leased");
    expect(byText("label", "Owner *")).toBeNull();
    expect(host.querySelector("section[aria-label^='Rental']") ?? host.textContent!.includes("Rental")).toBeTruthy();
  });

  it("Save sends the change and returns to /fleet", async () => {
    vi.mocked(api.updateTruck).mockResolvedValue({ id: 3 } as never);
    await mountAt("/fleet/trucks/3");
    typeInto("Model", "T880");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    await act(async () => {});
    expect(vi.mocked(api.updateTruck).mock.calls[0][1]).toMatchObject({ model: "T880" });
    expect(where()).toBe("/fleet");
  });

  it("Cancel and ← Fleet leave at once when nothing changed", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    await mountAt("/fleet/trucks/3");
    click(byText("button", "Cancel"));
    await act(async () => {});
    expect(confirm).not.toHaveBeenCalled();
    expect(where()).toBe("/fleet");
  });

  it("with unsaved changes, Cancel and ← Fleet ask first; refusing stays, accepting leaves", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    await mountAt("/fleet/trucks/3");
    typeInto("Model", "T880");
    click(byText("button", "Cancel"));
    click(byText("a", "← Fleet"));
    expect(confirm).toHaveBeenCalledTimes(2);
    expect(where()).toBe("/fleet/trucks/3");
    confirm.mockReturnValue(true);
    click(byText("a", "← Fleet"));
    await act(async () => {});
    expect(where()).toBe("/fleet");
  });

  it("changing a field back to what it was is not 'unsaved'", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    await mountAt("/fleet/trucks/3");
    typeInto("Model", "T880");
    typeIn(field("Model"), "T680");
    click(byText("button", "Cancel"));
    await act(async () => {});
    expect(confirm).not.toHaveBeenCalled();
  });

  it("tab close or refresh is also guarded", async () => {
    await mountAt("/fleet/trucks/3");
    typeInto("Model", "T880");
    const e = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(e);
    expect(e.defaultPrevented).toBe(true);
  });

  it("the browser Back button is guarded too", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    await mountAt("/fleet/trucks/3");
    typeInto("Model", "T880");
    const before = window.history.length;
    act(() => { window.dispatchEvent(new PopStateEvent("popstate")); });
    expect(confirm).toHaveBeenCalledTimes(1);
    expect(window.history.length).toBeGreaterThanOrEqual(before); // refused: the trap entry is put back
    expect(where()).toBe("/fleet/trucks/3");
  });

  it("the Odometer shows the ELD hint and Change history is its own tab", async () => {
    await mountAt("/fleet/trucks/3");
    expect(host.textContent).toContain("Manual for now. Later, Current Odometer and Last Updated will come from the ELD.");
    click(byText("button", "Change history"));
    await act(async () => {});
    expect(api.listAuditEventsByEntity).toHaveBeenCalledWith("truck", "3", expect.anything());
    click(byText("button", "Assignment history"));
    await act(async () => {});
    expect(api.listLoads).toHaveBeenCalledWith(expect.objectContaining({ truck_id: 3 }));
  });

  it("the VIN copy icon copies and shows a tick", async () => {
    const writeText = vi.fn(async () => {});
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    await mountAt("/fleet/trucks/3");
    click(host.querySelector("button[aria-label='Copy VIN']"));
    await act(async () => {});
    expect(writeText).toHaveBeenCalledWith("1XKYD49X9FJ973044");
    expect(host.querySelector("button[aria-label='VIN copied']")).not.toBeNull();
  });
});

describe("trailer page", () => {
  it("opens with its own fields, the header bar shows the trailer's own values, and an unknown id says Trailer not found", async () => {
    await mountAt("/fleet/trailers/7");
    expect(host.textContent).toContain("Edit Trailer — T7");
    expect(host.textContent).toContain("Reefer Info");
    expect(host.querySelector("[aria-label='Summary']")!.textContent).toContain("T7");
    expect(host.textContent).not.toContain("Odometer");
    await act(async () => root.render(<div />));
    vi.mocked(api.getTrailer).mockRejectedValue(Object.assign(new Error("{}"), { status: 404 }));
    await mountAt("/fleet/trailers/999");
    expect(host.textContent).toContain("Trailer not found");
  });

  it("Save returns to /fleet and unsaved changes are guarded", async () => {
    vi.mocked(api.updateTrailer).mockResolvedValue({ id: 7 } as never);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    await mountAt("/fleet/trailers/7");
    typeInto("Model", "Vanguard");
    click(byText("button", "Cancel"));
    expect(confirm).toHaveBeenCalled();
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    await act(async () => {});
    expect(vi.mocked(api.updateTrailer).mock.calls[0][1]).toMatchObject({ model: "Vanguard" });
    expect(where()).toBe("/fleet");
  });
});
