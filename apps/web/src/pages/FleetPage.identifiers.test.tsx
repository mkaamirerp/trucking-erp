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

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const page = (items: unknown[]) => ({ items, page: 1, size: 200, total: items.length }) as never;

beforeEach(() => {
  vi.mocked(api.listTrucks).mockResolvedValue(page([]));
  vi.mocked(api.listTrailers).mockResolvedValue(page([]));
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.clearAllMocks();
});

const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
const byText = (sel: string, text: string) => [...host.querySelectorAll(sel)].find((e) => e.textContent?.includes(text)) ?? null;
function type(sel: string, value: string) {
  const el = host.querySelector(sel) as HTMLInputElement | HTMLSelectElement;
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  act(() => {
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, value);
    el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
const fieldOf = (label: string) => [...host.querySelectorAll("label")].find((l) => l.textContent?.startsWith(label))!.parentElement!;

describe("capitals while typing", () => {
  it("Add Truck shows unit #, VIN, plate and region in capitals", async () => {
    await act(async () => root.render(<MemoryRouter initialEntries={["/fleet"]}><Routes><Route path="/fleet" element={<FleetPage />} /><Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} /><Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} /></Routes></MemoryRouter>));
    click(byText("button", "+ Add Truck"));
    type("input[placeholder='101']", "t01");
    type("input[placeholder='1HGBH41JXMN109186']", "1hgbh41jxmn109186");
    type("input[placeholder='ABC 1234']", "ab 12");
    type("input[placeholder='ON']", "on");
    expect((host.querySelector("input[placeholder='101']") as HTMLInputElement).value).toBe("T01");
    expect((host.querySelector("input[placeholder='ABC 1234']") as HTMLInputElement).value).toBe("AB 12");
    expect((host.querySelector("input[placeholder='ON']") as HTMLInputElement).value).toBe("ON");
    expect((host.querySelector("input[placeholder='1HGBH41JXMN109186']") as HTMLInputElement).value).toBe("1HGBH41JXMN109186");
  });

  it("Add Trailer too, and what is sent is in capitals", async () => {
    vi.mocked(api.createTrailer).mockResolvedValue({ id: 5 } as never);
    await act(async () => root.render(<MemoryRouter initialEntries={["/fleet"]}><Routes><Route path="/fleet" element={<FleetPage />} /><Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} /><Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} /></Routes></MemoryRouter>));
    click(byText("button", "Trailers"));
    click(byText("button", "+ Add Trailer"));
    type("form select", "company");
    type("input[placeholder='T-101']", "t-7");
    type("input[placeholder='1HGBH41JXMN109186']", "1hgbh41jxmn109186");
    type("input[placeholder='2024']", "2021");
    type("input[placeholder='Wabash']", "Great Dane");
    type("input[placeholder='ABC 1234']", "tr 9");
    type("input[placeholder='ON']", "qc");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    const sent = vi.mocked(api.createTrailer).mock.calls[0][0] as Record<string, unknown>;
    expect(sent).toMatchObject({ unit_number: "T-7", vin: "1HGBH41JXMN109186", plate_number: "TR 9", plate_region: "QC", make: "Great Dane" });
  });
});

describe("number and VIN errors from the server", () => {
  async function fillAndSubmit(msgField: string, msg: string, kind: "truck" | "trailer") {
    const rejection = new Error(JSON.stringify({ detail: [{ loc: ["body", msgField], msg, type: "value_error" }] }));
    vi.mocked(kind === "truck" ? api.createTruck : api.createTrailer).mockRejectedValue(rejection);
    await act(async () => root.render(<MemoryRouter initialEntries={["/fleet"]}><Routes><Route path="/fleet" element={<FleetPage />} /><Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} /><Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} /></Routes></MemoryRouter>));
    if (kind === "trailer") click(byText("button", "Trailers"));
    click(byText("button", kind === "truck" ? "+ Add Truck" : "+ Add Trailer"));
    type("form select", "company");
    type(kind === "truck" ? "input[placeholder='101']" : "input[placeholder='T-101']", "101");
    type("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    type("input[placeholder='2024']", "2021");
    type(kind === "truck" ? "input[placeholder='Freightliner']" : "input[placeholder='Wabash']", "Volvo");
    type("input[placeholder='ABC 1234']", "AB 123");
    type("input[placeholder='ON']", "ON");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
  }

  it.each([["truck"], ["trailer"]] as const)("%s: a number used before shows under Unit #", async (kind) => {
    const msg = `Unit number 101 was already used by another ${kind} and cannot be used again.`;
    await fillAndSubmit("unit_number", msg, kind);
    expect(fieldOf("Unit #").textContent).toContain(msg);
  });

  it("trailer: a duplicate VIN shows under VIN", async () => {
    await fillAndSubmit("vin", "VIN is already in the database", "trailer");
    expect(fieldOf("VIN").textContent).toContain("VIN is already in the database");
  });
});
