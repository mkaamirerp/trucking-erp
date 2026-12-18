// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/api", () => ({
  listAuditEventsByEntity: vi.fn(async () => []),
  listTrucks: vi.fn(),
  getTruck: vi.fn(),
  getTrailer: vi.fn(),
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
  listApplicationEquipment: vi.fn(async () => []),
  findFleetDuplicates: vi.fn(async () => []),
  getFleetFileInfo: vi.fn(async () => null),
  getFleetFile: vi.fn(async () => new Blob(["x"], { type: "image/png" })),
  uploadFleetFile: vi.fn(async () => ({ id: 2 })),
  emailFleetFile: vi.fn(),
  changeFleetStatus: vi.fn(async () => ({})),
  getFleetStatusHistory: vi.fn(async () => []),
  listFleetPermits: vi.fn(async () => []),
  saveFleetPermits: vi.fn(async () => []),
}));
import * as api from "@/api";
import FleetPage from "./FleetPage";
import FleetUnitPage from "./FleetUnitPage";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const page = (items: unknown[]) => ({ items, page: 1, size: 200, total: items.length }) as never;
const trailer = (extra: Record<string, unknown> = {}) => ({
  id: 7, unit_number: "T7", vin: "1HGBH41JXMN109186", year: 2020, make: "Wabash", plate_number: "TR7", plate_region: "ON",
  ownership_type: "company", status: "active", trailer_type: "dry_van", ...extra,
});
const truck = (extra: Record<string, unknown> = {}) => ({
  id: 3, unit_number: "101", vin: "1HGBH41JXMN109186", year: 2020, make: "Volvo", plate_number: "AB1", plate_region: "ON",
  ownership_type: "company", status: "active", ...extra,
});

beforeEach(() => {
  vi.mocked(api.listTrucks).mockResolvedValue(page([]));
  vi.mocked(api.listTrailers).mockResolvedValue(page([]));
  vi.mocked(api.findFleetDuplicates).mockResolvedValue([]);
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.clearAllMocks();
});

const mount = async () => act(async () => root.render(<MemoryRouter initialEntries={["/fleet"]}><Routes><Route path="/fleet" element={<FleetPage />} /><Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} /><Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} /></Routes></MemoryRouter>));
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
const byText = (sel: string, text: string) => [...host.querySelectorAll(sel)].find((e) => e.textContent?.trim() === text || e.textContent?.includes(text)) ?? null;
function type(sel: string, value: string) {
  const el = host.querySelector(sel) as HTMLInputElement | HTMLSelectElement;
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  act(() => {
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, value);
    el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
const optionLabels = (sel: string) => [...(host.querySelector(sel)?.querySelectorAll("option") ?? [])].map((o) => o.textContent);
const submit = () => act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });

// Edit is a full page now (owner 2026-12-18): open it at its route.
async function openUnit(kind: "truck" | "trailer", row: Record<string, unknown>) {
  vi.mocked(kind === "truck" ? api.getTruck : api.getTrailer).mockResolvedValue(row as never);
  await act(async () => root.render(
    <MemoryRouter initialEntries={[`/fleet/${kind}s/${row.id}`]}>
      <Routes>
        <Route path="/fleet/trucks/:id" element={<FleetUnitPage kind="truck" />} />
        <Route path="/fleet/trailers/:id" element={<FleetUnitPage kind="trailer" />} />
        <Route path="/fleet" element={<div>Fleet list</div>} />
      </Routes>
    </MemoryRouter>));
  await act(async () => {});
}
const openEditTrailer = (row: Record<string, unknown>) => openUnit("trailer", row);
const openEditTruck = (row: Record<string, unknown>) => openUnit("truck", row);

describe("trailer Axle configuration and Size (Add)", () => {
  async function openAdd() {
    await mount();
    click(byText("button", "Trailers"));
    click(byText("button", "+ Add Trailer"));
    type("form select", "company");
    type("input[placeholder='T-101']", "t-7");
    type("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    type("input[placeholder='2024']", "2021");
    type("input[placeholder='Wabash']", "Great Dane");
    type("input[placeholder='ABC 1234']", "TR 9");
    type("input[placeholder='ON']", "ON");
  }

  it("offers the agreed choices and no free axle or length box", async () => {
    await openAdd();
    expect(optionLabels("select[aria-label='Axle configuration']")).toEqual(["—", "Single (1)", "Tandem (2)", "Tridem (3)"]);
    expect(optionLabels("select[aria-label='Size']")).toEqual(["—", "53 ft", "48 ft", "45 ft", "40 ft", "28 ft", "Other"]);
    expect(host.querySelector("input[placeholder='53']")).toBeNull();
  });

  it("a preset size and Tandem are saved as 48 and 2", async () => {
    vi.mocked(api.createTrailer).mockResolvedValue({ id: 9 } as never);
    await openAdd();
    type("select[aria-label='Size']", "48");
    type("select[aria-label='Axle configuration']", "2");
    expect(host.querySelector("input[aria-label='Size in feet']")).toBeNull();
    await submit();
    expect(vi.mocked(api.createTrailer).mock.calls[0][0]).toMatchObject({ length_ft: 48, num_axles: 2 });
  });

  it("Other asks for the feet and saves what is typed", async () => {
    vi.mocked(api.createTrailer).mockResolvedValue({ id: 9 } as never);
    await openAdd();
    type("select[aria-label='Size']", "other");
    type("input[aria-label='Size in feet']", "37");
    type("select[aria-label='Axle configuration']", "3");
    await submit();
    expect(vi.mocked(api.createTrailer).mock.calls[0][0]).toMatchObject({ length_ft: 37, num_axles: 3 });
  });
});

describe("trailer Edit shows existing values correctly", () => {
  it("a standard size and axle count show as their choices", async () => {
    await openEditTrailer(trailer({ length_ft: 53, num_axles: 2 }));
    expect((host.querySelector("select[aria-label='Size']") as HTMLSelectElement).value).toBe("53");
    expect((host.querySelector("select[aria-label='Axle configuration']") as HTMLSelectElement).value).toBe("2");
    expect(host.querySelector("input[aria-label='Size in feet']")).toBeNull();
  });

  it("an odd size shows as Other with its feet, and an odd axle count is kept as its own choice", async () => {
    vi.mocked(api.updateTrailer).mockResolvedValue({ id: 7 } as never);
    await openEditTrailer(trailer({ length_ft: 37, num_axles: 4 }));
    expect((host.querySelector("select[aria-label='Size']") as HTMLSelectElement).value).toBe("other");
    expect((host.querySelector("input[aria-label='Size in feet']") as HTMLInputElement).value).toBe("37");
    const axle = host.querySelector("select[aria-label='Axle configuration']") as HTMLSelectElement;
    expect(axle.value).toBe("4");
    expect([...axle.options].map((o) => o.textContent)).toContain("4 axles (existing)");
    await submit();
    expect(vi.mocked(api.updateTrailer).mock.calls[0][1]).toMatchObject({ length_ft: 37, num_axles: 4 });
  });

  it("no size or axles saved shows the empty choice", async () => {
    await openEditTrailer(trailer());
    expect((host.querySelector("select[aria-label='Size']") as HTMLSelectElement).value).toBe("");
    expect((host.querySelector("select[aria-label='Axle configuration']") as HTMLSelectElement).value).toBe("");
  });
});

describe("saved registration and insurance files on the Edit panel", () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => "blob:preview");
    URL.revokeObjectURL = vi.fn();
    vi.mocked(api.getFleetFileInfo).mockResolvedValue(null);
  });
  const card = (type: string) => host.querySelector(`[data-testid='file-${type}']`)!;

  it.each([["trucks", () => openEditTruck(truck()), 3], ["trailers", () => openEditTrailer(trailer()), 7]] as const)(
    "%s: a saved registration shows a picture, download, email and replace", async (kind, open, id) => {
      vi.mocked(api.getFleetFileInfo).mockImplementation(async (_k, _i, type) => (type === "registration" ? { id: 1, filename: "r" } : null));
      await open();
      await act(async () => {});
      expect(vi.mocked(api.getFleetFile)).toHaveBeenCalledWith(kind, id, "registration");
      expect(card("registration").querySelector("img")!.getAttribute("src")).toBe("blob:preview");
      expect(card("registration").querySelector("a[download]")!.textContent).toBe("Download");
      expect(card("registration").textContent).toContain("Email to…");
      expect(card("registration").textContent).toContain("Replace");
      expect(card("insurance").textContent).toContain("Upload insurance");
    });

  it("offers an upload when nothing is saved, also when the lookup fails", async () => {
    vi.mocked(api.getFleetFileInfo).mockRejectedValue(new Error("403"));
    await openEditTruck(truck());
    expect(card("registration").textContent).toContain("Upload registration");
  });
});

describe("duplicate warning", () => {
  const match = { id: 9, unit_number: "001", vin: "1HGBH41JXMN109186", year: 2015, make: "Kenworth", model: "T680", plate_number: "PB54089",
    plate_region: "ON", registered_owner_name: "Zayan Logistics Inc.", plate_owner_name: null, status: "active", vin_match: true, plate_match: true };
  const fill = async () => {
    vi.mocked(api.findFleetDuplicates).mockResolvedValue([match]);
    await mount();
    click(byText("button", "+ Add Truck"));
    type("form select", "company");
    type("input[placeholder='101']", "102");
    type("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    type("input[placeholder='2024']", "2015");
    type("input[placeholder='Freightliner']", "Kenworth");
    type("input[placeholder='ABC 1234']", "PB54089");
    type("input[placeholder='ON']", "ON");
    await submit();
  };

  it("shows plate, unit number and registered name, and Cancel saves nothing", async () => {
    await fill();
    const box = document.querySelector("[role='alertdialog']")!;
    for (const text of ["PB54089", "001", "Zayan Logistics Inc.", "same VIN", "same plate"]) expect(box.textContent).toContain(text);
    click([...box.querySelectorAll("button")].find((b) => b.textContent === "Cancel")!);
    await act(async () => {});
    expect(api.createTruck).not.toHaveBeenCalled();
  });

  it("Continue goes on to save", async () => {
    vi.mocked(api.createTruck).mockResolvedValue({ id: 1 } as never);
    await fill();
    click([...document.querySelectorAll("[role='alertdialog'] button")].find((b) => b.textContent === "Continue")!);
    await act(async () => {});
    expect(api.createTruck).toHaveBeenCalledTimes(1);
  });
});

describe("VIN problems", () => {
  const fieldOf = (label: string) => [...host.querySelectorAll("label")].find((l) => l.textContent?.startsWith(label))!.parentElement!;

  it("a duplicate truck VIN from the server shows under the VIN box", async () => {
    vi.mocked(api.createTruck).mockRejectedValue(new Error(JSON.stringify({ detail: [{ loc: ["body", "vin"], msg: "VIN is already in the database", type: "value_error" }] })));
    await mount();
    click(byText("button", "+ Add Truck"));
    type("form select", "company");
    type("input[placeholder='101']", "101");
    type("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    type("input[placeholder='2024']", "2021");
    type("input[placeholder='Freightliner']", "Volvo");
    type("input[placeholder='ABC 1234']", "AB 123");
    type("input[placeholder='ON']", "ON");
    await submit();
    expect(fieldOf("VIN").textContent).toContain("VIN is already in the database");
  });

  it.each([["truck"], ["trailer"]] as const)("%s: a badly formed VIN is only a warning and does not block saving", async (kind) => {
    const create = kind === "truck" ? api.createTruck : api.createTrailer;
    vi.mocked(create).mockResolvedValue({ id: 1 } as never);
    await mount();
    if (kind === "trailer") click(byText("button", "Trailers"));
    click(byText("button", kind === "truck" ? "+ Add Truck" : "+ Add Trailer"));
    type("form select", "company");
    type(kind === "truck" ? "input[placeholder='101']" : "input[placeholder='T-101']", "101");
    type("input[placeholder='1HGBH41JXMN109186']", "SHORT1");
    type("input[placeholder='2024']", "2021");
    type(kind === "truck" ? "input[placeholder='Freightliner']" : "input[placeholder='Wabash']", "Volvo");
    type("input[placeholder='ABC 1234']", "AB 123");
    type("input[placeholder='ON']", "ON");
    expect(fieldOf("VIN").textContent).toContain("A VIN has 17 characters");
    await submit();
    expect(create).toHaveBeenCalledTimes(1);
    expect(vi.mocked(create).mock.calls[0][0]).toMatchObject({ vin: "SHORT1" });
  });
});
