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
  listTruckAssetTypeSuggestions: vi.fn(async () => ["Day Cab", "Van"]),
  readRegistration: vi.fn(),
  uploadRegistrationDocument: vi.fn(),
}));
import * as api from "@/api";
import FleetPage from "./FleetPage";
import FleetUnitPage from "./FleetUnitPage";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
const truck = (id: number, unit: string, extra: Record<string, unknown> = {}) => ({ id, unit_number: unit, vin: `VIN${id}`, status: "active", ...extra });

beforeEach(() => {
  vi.mocked(api.listTrucks).mockResolvedValue({ items: [truck(1, "101"), truck(2, "202")], page: 1, size: 200, total: 2 } as never);
  vi.mocked(api.listTrailers).mockResolvedValue({ items: [], page: 1, size: 200, total: 0 } as never);
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.clearAllMocks();
  vi.useRealTimers();
});

async function mount() {
  await act(async () => root.render(<MemoryRouter initialEntries={["/fleet"]}><Routes><Route path="/fleet" element={<FleetPage />} /><Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} /><Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} /></Routes></MemoryRouter>));
}
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
const byText = (sel: string, text: string) => [...host.querySelectorAll(sel)].find((e) => e.textContent?.includes(text)) ?? null;
function setValue(el: HTMLSelectElement | HTMLInputElement, value: string) {
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, "value")!.set!;
  act(() => {
    setter.call(el, value);
    el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
const lessorAccordion = () => host.querySelector("section[aria-label='Rental / lease company']");

describe("Rental / lease accordion on the Add forms", () => {
  async function openAdd(label: string) {
    await mount();
    if (label.includes("Trailer")) click(byText("button", "Trailers"));
    click(byText("button", label));
  }
  const ownership = () => host.querySelector("form select") as HTMLSelectElement;

  it.each([["+ Add Truck"], ["+ Add Trailer"]])("%s: hidden until rental or leased, hidden again for company and owner operator", async (label) => {
    await openAdd(label);
    expect(lessorAccordion()).toBeNull();
    for (const [type, shown] of [["rental", true], ["company", false], ["leased", true], ["owner_operator", false]] as const) {
      setValue(ownership(), type);
      expect(!!lessorAccordion()).toBe(shown);
    }
    setValue(ownership(), "rental");
    expect(lessorAccordion()!.textContent).toContain("Rental / lease company");
    expect(["Company name", "Address", "Phone", "Email", "Fax"].every((l) => lessorAccordion()!.querySelector(`input[aria-label='${l}']`))).toBe(true);
  });

  it("truck: asset type is a free-text field in the form with the suggestions attached", async () => {
    await openAdd("+ Add Truck");
    await act(async () => {});  // let the suggestion request finish
    const input = host.querySelector("input[aria-label='Asset type']") as HTMLInputElement;
    expect(input).not.toBeNull();
    expect([...host.querySelectorAll("datalist option")].map((o) => o.getAttribute("value"))).toEqual(["Day Cab", "Van"]);
  });

  it("trailer form has no asset type field", async () => {
    await openAdd("+ Add Trailer");
    expect(host.querySelector("input[aria-label='Asset type']")).toBeNull();
  });

  it("saving a rental truck sends the typed company details and asset type as typed", async () => {
    vi.mocked(api.createTruck).mockResolvedValue({ id: 9 } as never);
    await openAdd("+ Add Truck");
    setValue(ownership(), "rental");
    const val = (sel: string, v: string) => setValue(host.querySelector(sel) as HTMLInputElement, v);
    val("input[placeholder='101']", "R-9");
    val("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    val("input[placeholder='2024']", "2021");
    val("input[placeholder='Freightliner']", "Volvo");
    val("input[placeholder='ABC 1234']", "AB 123");
    val("input[placeholder='ON']", "ON");
    val("input[aria-label='Asset type']", "  Brand new type ");
    val("input[aria-label='Company name']", "Example Rentals Ltd");
    val("input[aria-label='Phone']", "555-0100");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    expect(api.createTruck).toHaveBeenCalledTimes(1);
    const sent = vi.mocked(api.createTruck).mock.calls[0][0] as Record<string, unknown>;
    expect(sent).toMatchObject({ ownership_type: "rental", asset_type: "Brand new type", lessor_name: "Example Rentals Ltd", lessor_phone: "555-0100" });
    expect(sent.lessor_fax).toBeUndefined();
  });

  it("values typed in the rental section are kept (sent) if the owner flips to company before saving", async () => {
    vi.mocked(api.createTruck).mockResolvedValue({ id: 9 } as never);
    await openAdd("+ Add Truck");
    setValue(ownership(), "leased");
    setValue(host.querySelector("input[aria-label='Company name']") as HTMLInputElement, "Lease Co");
    setValue(ownership(), "company");
    expect(lessorAccordion()).toBeNull();
    const val = (sel: string, v: string) => setValue(host.querySelector(sel) as HTMLInputElement, v);
    val("input[placeholder='101']", "R-9"); val("input[placeholder='1HGBH41JXMN109186']", "1HGBH41JXMN109186");
    val("input[placeholder='2024']", "2021"); val("input[placeholder='Freightliner']", "Volvo");
    val("input[placeholder='ABC 1234']", "AB 123"); val("input[placeholder='ON']", "ON");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    expect((vi.mocked(api.createTruck).mock.calls[0][0] as Record<string, unknown>).lessor_name).toBe("Lease Co");
  });
});

describe("Fleet search", () => {
  const search = () => host.querySelector("input[aria-label='Search fleet']") as HTMLInputElement;

  it("starts with the full list, then asks the server for the typed text after a short delay", async () => {
    vi.useFakeTimers();
    await mount();
    await act(async () => { vi.advanceTimersByTime(400); });
    expect(vi.mocked(api.listTrucks).mock.calls.at(-1)![0]).toMatchObject({ q: "" });
    expect(host.textContent).toContain("101");
    vi.mocked(api.listTrucks).mockResolvedValue({ items: [truck(2, "202")], page: 1, size: 200, total: 1 } as never);
    setValue(search(), "20");
    expect(vi.mocked(api.listTrucks).mock.calls.at(-1)![0]).toMatchObject({ q: "" });  // not yet: still waiting
    await act(async () => { vi.advanceTimersByTime(400); });
    expect(vi.mocked(api.listTrucks).mock.calls.at(-1)![0]).toMatchObject({ q: "20" });
    expect(vi.mocked(api.listTrailers).mock.calls.at(-1)![0]).toMatchObject({ q: "20" });
    expect(host.textContent).toContain("202");
    expect(host.textContent).not.toContain("101");
  });

  it("shows No matches when nothing is found and the full list again when the box is cleared", async () => {
    vi.useFakeTimers();
    await mount();
    await act(async () => { vi.advanceTimersByTime(400); });
    vi.mocked(api.listTrucks).mockResolvedValue({ items: [], page: 1, size: 200, total: 0 } as never);
    setValue(search(), "zzz");
    await act(async () => { vi.advanceTimersByTime(400); });
    expect(host.textContent).toContain("No matches for “zzz”.");
    expect(host.textContent).not.toContain("No trucks yet");
    vi.mocked(api.listTrucks).mockResolvedValue({ items: [truck(1, "101"), truck(2, "202")], page: 1, size: 200, total: 2 } as never);
    setValue(search(), "");
    await act(async () => { vi.advanceTimersByTime(400); });
    expect(host.textContent).toContain("101");
    expect(host.textContent).toContain("202");
    expect(host.textContent).not.toContain("No matches");
  });

  it("applies to the tab being shown: the trailers tab shows trailer matches and its own No matches", async () => {
    vi.useFakeTimers();
    await mount();
    await act(async () => { vi.advanceTimersByTime(400); });
    click(byText("button", "Trailers"));
    vi.mocked(api.listTrailers).mockResolvedValue({ items: [], page: 1, size: 200, total: 0 } as never);
    setValue(search(), "nope");
    await act(async () => { vi.advanceTimersByTime(400); });
    expect(host.textContent).toContain("No matches for “nope”.");
  });
});
