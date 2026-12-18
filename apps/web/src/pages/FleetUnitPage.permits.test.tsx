// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/api", () => ({
  listAuditEventsByEntity: vi.fn(async () => []), getTruck: vi.fn(), getTrailer: vi.fn(), listTrucks: vi.fn(async () => ({ items: [], total: 0 })), listTrailers: vi.fn(async () => ({ items: [], total: 0 })),
  createTruck: vi.fn(), createTrailer: vi.fn(), updateTruck: vi.fn(), updateTrailer: vi.fn(), listLoads: vi.fn(async () => ({ items: [] })),
  listFleetOwnerCandidates: vi.fn(async () => []), listTruckAssetTypeSuggestions: vi.fn(async () => []), listTerminals: vi.fn(async () => ({ items: [] })),
  readRegistration: vi.fn(), uploadRegistrationDocument: vi.fn(), listApplicationEquipment: vi.fn(async () => []), attachDocumentFromApplication: vi.fn(),
  findFleetDuplicates: vi.fn(async () => []), getFleetFileInfo: vi.fn(async () => null), getFleetFile: vi.fn(async () => new Blob(["x"], { type: "application/pdf" })),
  uploadFleetFile: vi.fn(async () => ({ id: 1 })), emailFleetFile: vi.fn(async () => ({ queued: true })), changeFleetStatus: vi.fn(), getFleetStatusHistory: vi.fn(async () => []),
  listFleetPermits: vi.fn(), saveFleetPermits: vi.fn(),
}));
import * as api from "@/api";
import FleetUnitPage from "./FleetUnitPage";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
let host: HTMLDivElement; let root: Root;
const day = (n: number) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const P = (id: number, t: string, expiry: string | null, has = false) => ({ id, permit_type: t, expiry_date: expiry, starting: true, has_file: has });
const TRUCK = { id: 3, unit_number: "001", vin: "1XKYD49X9FJ973044", year: 2015, make: "Kenworth", plate_number: "PB54089", plate_region: "ON", ownership_type: "company", status: "active", insurance_expiry: day(-5) };

beforeEach(() => { host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host); });
afterEach(() => { act(() => root.unmount()); host.remove(); vi.clearAllMocks(); });

const at = async (path: string) => {
  await act(async () => root.render(<MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/fleet" element={<div data-testid="list">list</div>} />
    <Route path="/fleet/trucks/new" element={<FleetUnitPage kind="truck" isNew />} />
    <Route path="/fleet/trailers/new" element={<FleetUnitPage kind="trailer" isNew />} />
    <Route path="/fleet/trucks/:id" element={<FleetUnitPage kind="truck" />} />
  </Routes></MemoryRouter>));
  await act(async () => {});
};
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
function setVal(el: Element, v: string) {
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  act(() => { Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, v); el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true })); });
}
const field = (label: string) => [...host.querySelectorAll("label")].find((l) => l.textContent?.replace(/\s*\*$/, "").trim() === label)!.parentElement!.querySelector("input,select")!;
const row = (t: string) => host.querySelector(`[data-testid='permit-${t}']`)!;
const header = () => host.querySelector("[aria-label='Summary']")!;

describe("Permits & Compliance on the edit page", () => {
  beforeEach(() => {
    vi.mocked(api.getTruck).mockResolvedValue(TRUCK as never);
    vi.mocked(api.listFleetPermits).mockResolvedValue([P(1, "Plate sticker", day(-3)), P(2, "Annual safety (CVIP)", day(12), true), P(3, "Emissions", null), P(4, "NY HUT decal", day(200)), P(5, "IFTA decal", day(200)), P(6, "IRP cab card", day(200))] as never);
  });

  it("every row has its own chip; the header lists red first, then amber, then grey", async () => {
    await at("/fleet/trucks/3");
    expect(row("Plate sticker").querySelector("[data-level]")!.getAttribute("data-level")).toBe("red");
    expect(row("Annual safety (CVIP)").querySelector("[data-level]")!.getAttribute("data-level")).toBe("amber");
    expect(row("Emissions").querySelector("[data-level]")!.textContent).toBe("Not set");
    expect(row("NY HUT decal").querySelector("[data-level]")!.getAttribute("data-level")).toBe("ok");
    const chips = [...header().querySelectorAll("[data-level]")].map((c) => c.textContent);
    expect(chips).toEqual(["● Plate sticker expired", "● Insurance expired", "● Annual safety (CVIP) expires in 12 days", "● Emissions not set"]);
  });

  it("an empty clip uploads; a filled clip opens View, Download, Email to… and Replace", async () => {
    await at("/fleet/trucks/3");
    const empty = row("Plate sticker").querySelector("button[aria-label='Plate sticker file']")!;
    expect(empty.getAttribute("aria-haspopup")).toBeNull();
    const filled = row("Annual safety (CVIP)").querySelector("button[aria-label='Annual safety (CVIP) file']")!;
    expect(filled.getAttribute("aria-haspopup")).toBe("menu");
    click(filled);
    expect([...host.querySelectorAll("[role='menuitem']")].map((m) => m.textContent)).toEqual(["View", "Download", "Email to…", "Replace"]);
    click([...host.querySelectorAll("[role='menuitem']")].find((m) => m.textContent === "Email to…")!);
    setVal(host.querySelector("input[aria-label='Email address']")!, "boss@example.com");
    await act(async () => { click([...host.querySelectorAll("button")].find((b) => b.textContent === "Send")!); });
    expect(api.emailFleetFile).toHaveBeenCalledWith("trucks", 3, "permit_2", "boss@example.com", "");
  });

  it("changing a date and saving sends the permits; + Add document adds a custom row with the same chip rule", async () => {
    vi.mocked(api.updateTruck).mockResolvedValue({ id: 3 } as never);
    vi.mocked(api.saveFleetPermits).mockResolvedValue([] as never);
    await at("/fleet/trucks/3");
    click([...host.querySelectorAll("button")].find((b) => b.textContent === "+ Add document")!);
    setVal(host.querySelector("input[aria-label='New document type']")!, "Oversize permit");
    click([...host.querySelectorAll("button")].find((b) => b.textContent === "Add")!);
    expect(row("Oversize permit").querySelector("[data-level]")!.textContent).toBe("Not set");
    setVal(host.querySelector("input[aria-label='Oversize permit expiry']")!, day(-1));
    expect(row("Oversize permit").querySelector("[data-level]")!.getAttribute("data-level")).toBe("red");
    setVal(host.querySelector("input[aria-label='Emissions expiry']")!, day(90));
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    await act(async () => {});
    const items = vi.mocked(api.saveFleetPermits).mock.calls[0][2];
    expect(items).toContainEqual({ permit_type: "Emissions", expiry_date: day(90) });
    expect(items).toContainEqual({ permit_type: "Oversize permit", expiry_date: day(-1) });
    expect(host.querySelector("[data-testid='list']")).not.toBeNull();
  });
});

describe("Add Truck / Add Trailer are full pages", () => {
  it("/fleet/trucks/new: New truck bar with Upload registration, no tabs, Add Truck button, no drawer", async () => {
    await at("/fleet/trucks/new");
    expect(host.textContent).toContain("New truck");
    expect([...host.querySelectorAll("button")].some((b) => b.textContent === "Upload registration")).toBe(true);
    expect(host.querySelector("[role='tab']")).toBeNull();
    expect(host.querySelector("button[type='submit']")!.textContent).toBe("Add Truck");
    expect(host.querySelector("[aria-label='Summary']")).toBeNull();
    expect(host.querySelector("[role='dialog']")).toBeNull();
    expect((field("Ownership type") as HTMLSelectElement).value).toBe("");
    expect(["Plate sticker", "Annual safety (CVIP)", "Emissions", "NY HUT decal", "IFTA decal", "IRP cab card"].every((t) => row(t))).toBe(true);
  });

  it("required fields block Add; a filled form creates the truck, then saves its permit dates", async () => {
    vi.mocked(api.createTruck).mockResolvedValue({ id: 55 } as never);
    vi.mocked(api.saveFleetPermits).mockResolvedValue([] as never);
    await at("/fleet/trucks/new");
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    expect(api.createTruck).not.toHaveBeenCalled();
    expect(host.textContent).toContain("Please fix the highlighted fields");
    setVal(field("Ownership type"), "company"); setVal(field("Unit #"), "205"); setVal(field("Year"), "2021"); setVal(field("VIN"), "1HGBH41JXMN109186");
    setVal(field("Make"), "Volvo"); setVal(field("Plate #"), "AB 1234"); setVal(field("Plate Region"), "ON");
    setVal(host.querySelector("input[aria-label='Plate sticker expiry']")!, day(40));
    await act(async () => { (host.querySelector("form") as HTMLFormElement).requestSubmit(); });
    await act(async () => {});
    expect(api.createTruck).toHaveBeenCalledWith(expect.objectContaining({ unit_number: "205", status: "active", ownership_type: "company" }));
    expect(api.saveFleetPermits).toHaveBeenCalledWith("trucks", 55, expect.arrayContaining([{ permit_type: "Plate sticker", expiry_date: day(40) }]));
    expect(host.querySelector("[data-testid='list']")).not.toBeNull();
  });

  it("/fleet/trailers/new lists only Plate sticker and Annual safety (CVIP)", async () => {
    await at("/fleet/trailers/new");
    expect(host.textContent).toContain("New trailer");
    expect([...host.querySelectorAll("[data-testid^='permit-']")].map((e) => e.getAttribute("data-testid"))).toEqual(["permit-Plate sticker", "permit-Annual safety (CVIP)"]);
    expect(host.querySelector("button[type='submit']")!.textContent).toBe("Add Trailer");
  });
});
