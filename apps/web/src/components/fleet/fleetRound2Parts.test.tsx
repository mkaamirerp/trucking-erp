// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../api", () => ({ listTruckAssetTypeSuggestions: vi.fn() }));
import { listTruckAssetTypeSuggestions } from "../../api";
import AssetTypeInput from "./AssetTypeInput";
import FleetSearchBox from "./FleetSearchBox";
import FormField from "./FormField";
import LessorFields from "./LessorFields";
import { emptyLessor } from "../../lib/fleetForm";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

function typeInto(el: HTMLInputElement, value: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  act(() => {
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

describe("FormField marks", () => {
  it("a medium field says Please check and is highlighted; a high field has no mark", () => {
    act(() =>
      root.render(
        <>
          <FormField label="Plate #" check><input /></FormField>
          <FormField label="Make"><input /></FormField>
        </>,
      ),
    );
    const marked = host.querySelectorAll("[data-check='true']");
    expect(marked).toHaveLength(1);
    expect(marked[0].textContent).toContain("Please check");
    expect(marked[0].className).toContain("ring-amber-500");
    expect(host.textContent?.match(/Please check/g)).toHaveLength(1);
  });
  it("keeps the VIN callout text when one is given", () => {
    act(() => root.render(<FormField label="VIN" highlight callout="Please check this one carefully"><input /></FormField>));
    expect(host.textContent).toContain("Please check this one carefully");
  });
});

describe("LessorFields", () => {
  it("renders the five fields and reports typing", () => {
    const onChange = vi.fn();
    act(() => root.render(<LessorFields values={emptyLessor()} onChange={onChange} />));
    expect(["Company name", "Address", "Phone", "Email", "Fax"].every((l) => host.querySelector(`input[aria-label='${l}']`))).toBe(true);
    typeInto(host.querySelector("input[aria-label='Phone']")!, "555-0100");
    expect(onChange).toHaveBeenCalledWith("lessor_phone", "555-0100");
  });
});

describe("AssetTypeInput", () => {
  it("offers the suggestions in a list but stays a free-text box", async () => {
    vi.mocked(listTruckAssetTypeSuggestions).mockResolvedValue(["Bunk Bed", "Day Cab", "Pickup Truck"]);
    const onChange = vi.fn();
    await act(async () => root.render(<AssetTypeInput value="" onChange={onChange} />));
    const input = host.querySelector("input")!;
    const options = [...host.querySelectorAll("datalist option")].map((o) => o.getAttribute("value"));
    expect(options).toEqual(["Bunk Bed", "Day Cab", "Pickup Truck"]);
    expect(input.getAttribute("list")).toBe(host.querySelector("datalist")!.id);
    expect(host.querySelector("select")).toBeNull();
    typeInto(input, "Brand new type");
    expect(onChange).toHaveBeenCalledWith("Brand new type");
  });
  it("still works as a plain text box when the suggestion call fails", async () => {
    vi.mocked(listTruckAssetTypeSuggestions).mockRejectedValue(new Error("down"));
    await act(async () => root.render(<AssetTypeInput value="Van" onChange={() => {}} />));
    expect(host.querySelector("input")!.value).toBe("Van");
    expect(host.querySelectorAll("datalist option")).toHaveLength(0);
  });
});

describe("FleetSearchBox", () => {
  it("waits a moment after typing, then searches with the trimmed text; clearing gives the empty search", () => {
    vi.useFakeTimers();
    const onSearch = vi.fn();
    act(() => root.render(<FleetSearchBox onSearch={onSearch} />));
    act(() => { vi.advanceTimersByTime(400); });
    expect(onSearch).toHaveBeenLastCalledWith("");
    onSearch.mockClear();
    const input = host.querySelector("input")!;
    typeInto(input, "  kw");
    typeInto(input, "  kw 12 ");
    act(() => { vi.advanceTimersByTime(100); });
    expect(onSearch).not.toHaveBeenCalled();
    act(() => { vi.advanceTimersByTime(300); });
    expect(onSearch).toHaveBeenCalledTimes(1);
    expect(onSearch).toHaveBeenCalledWith("kw 12");
    typeInto(input, "");
    act(() => { vi.advanceTimersByTime(400); });
    expect(onSearch).toHaveBeenLastCalledWith("");
  });
});
