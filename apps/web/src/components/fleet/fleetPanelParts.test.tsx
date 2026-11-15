// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../api", () => ({ readRegistration: vi.fn() }));
import { readRegistration } from "../../api";
import AccordionSection from "./AccordionSection";
import FleetPanel from "./FleetPanel";
import RegistrationUpload from "./RegistrationUpload";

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
});

function panel(props: Partial<Parameters<typeof FleetPanel>[0]> = {}) {
  const onCancel = vi.fn();
  const onSubmit = vi.fn((e: React.FormEvent) => e.preventDefault());
  act(() =>
    root.render(
      <FleetPanel title="Add Truck Asset" formId="f1" dirty={false} onDirty={() => {}} onCancel={onCancel} onSubmit={onSubmit} saving={false} saveLabel="Add Truck" savingLabel="Adding…" error={null} {...props}>
        <input aria-label="unit" />
      </FleetPanel>,
    ),
  );
  return { onCancel, onSubmit };
}

describe("FleetPanel", () => {
  it("does not close when the outside area is clicked, even with typed data", () => {
    const { onCancel } = panel({ dirty: true });
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    act(() => {
      host.querySelector<HTMLElement>('[data-testid="fleet-panel-backdrop"]')!.click();
    });
    expect(onCancel).not.toHaveBeenCalled();
    expect(confirm).not.toHaveBeenCalled();
  });

  it("asks before closing with typed data and stays open on No", () => {
    const { onCancel } = panel({ dirty: true });
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    act(() => host.querySelector<HTMLElement>('[aria-label="Close"]')!.click());
    expect(confirm).toHaveBeenCalledTimes(1);
    expect(onCancel).not.toHaveBeenCalled();
    confirm.mockReturnValue(true);
    act(() => host.querySelector<HTMLElement>('[aria-label="Close"]')!.click());
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("closes without asking when nothing was typed", () => {
    const { onCancel } = panel({ dirty: false });
    const confirm = vi.spyOn(window, "confirm");
    act(() => host.querySelector<HTMLElement>('[aria-label="Close"]')!.click());
    expect(confirm).not.toHaveBeenCalled();
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("has Save at the top and at the bottom, both submitting the same form", () => {
    panel();
    const top = host.querySelector<HTMLButtonElement>('[data-testid="save-top"]')!;
    const bottom = host.querySelector<HTMLButtonElement>('[data-testid="save-bottom"]')!;
    expect(top.textContent).toBe("Add Truck");
    expect(bottom.textContent).toBe("Add Truck");
    expect(top.getAttribute("form")).toBe("f1");
    expect(host.querySelector("form#f1")).not.toBeNull();
    expect(bottom.closest("form")?.id).toBe("f1");
  });

  it("marks the form dirty when something is typed", () => {
    const onDirty = vi.fn();
    panel({ onDirty });
    const input = host.querySelector<HTMLInputElement>("input")!;
    act(() => {
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    expect(onDirty).toHaveBeenCalled();
  });
});

describe("AccordionSection", () => {
  it("each accordion has its own visible edit icon that opens it", () => {
    const onEdit = vi.fn();
    act(() =>
      root.render(
        <AccordionSection id="vehicle" title="Vehicle details" open={false} onToggle={() => {}} onEdit={onEdit}>
          <input aria-label="model" />
        </AccordionSection>,
      ),
    );
    const edit = host.querySelector<HTMLElement>('[aria-label="Edit Vehicle details"]')!;
    expect(edit).not.toBeNull();
    expect(edit.querySelector("svg")).not.toBeNull();
    expect(host.querySelector<HTMLElement>("#acc-vehicle")!.hidden).toBe(true);
    act(() => edit.click());
    expect(onEdit).toHaveBeenCalledTimes(1);
  });

  it("title toggles and an open section shows its fields", () => {
    const onToggle = vi.fn();
    act(() =>
      root.render(
        <AccordionSection id="required" title="Required details" open onToggle={onToggle} onEdit={() => {}}>
          <input aria-label="unit" />
        </AccordionSection>,
      ),
    );
    expect(host.querySelector<HTMLElement>("#acc-required")!.hidden).toBe(false);
    act(() => host.querySelector<HTMLElement>('[aria-expanded="true"]')!.click());
    expect(onToggle).toHaveBeenCalled();
  });
});

describe("RegistrationUpload box", () => {
  const ok = { status: "ok" as const, suggestions: { make: "Kenworth" }, warnings: [], not_read_clearly: [] };

  function box(onResult = vi.fn(), onClose = vi.fn(), kind: "trucks" | "trailers" = "trucks") {
    act(() => root.render(<RegistrationUpload kind={kind} open onClose={onClose} onResult={onResult} />));
    return { onResult, onClose };
  }
  const pick = async (file: File) => {
    const input = host.querySelector<HTMLInputElement>('[data-testid="registration-file"]')!;
    Object.defineProperty(input, "files", { value: [file], configurable: true });
    await act(async () => {
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
  };

  it("shows the title, the friendly text and the two buttons", () => {
    box();
    expect(host.textContent).toContain("Start with your registration");
    expect(host.textContent).toContain("Upload it and we'll fill in the truck for you. It only takes a few seconds.");
    const labels = [...host.querySelectorAll("button")].map((b) => b.textContent);
    expect(labels).toEqual(["Upload registration", "I don't have a registration"]);
  });

  it("uses the trailer wording for trailers", () => {
    box(vi.fn(), vi.fn(), "trailers");
    expect(host.textContent).toContain("fill in the trailer for you");
  });

  it("'I don't have a registration' closes the box without any upload", () => {
    const { onClose, onResult } = box();
    act(() => [...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith("I don't"))!.click());
    expect(onClose).toHaveBeenCalled();
    expect(onResult).not.toHaveBeenCalled();
    expect(readRegistration).not.toHaveBeenCalled();
  });

  it("shows progress steps while reading, then hands the result back", async () => {
    let resolve!: (v: typeof ok) => void;
    vi.mocked(readRegistration).mockReturnValue(new Promise((r) => (resolve = r as never)));
    const { onResult } = box();
    await pick(new File(["x"], "reg.pdf", { type: "application/pdf" }));
    const progress = host.querySelector('[data-testid="registration-progress"]')!;
    expect(progress.textContent).toContain("Reading your registration…");
    expect(progress.textContent).toContain("Checking the VIN…");
    expect(progress.textContent).toContain("Filling in your details…");
    await act(async () => resolve(ok));
    expect(onResult).toHaveBeenCalledWith(ok, expect.any(File));
  });

  it("not_available shows a plain message, fills nothing and keeps the manual form usable", async () => {
    vi.mocked(readRegistration).mockResolvedValue({ status: "not_available", message: "Reading a registration is not set up yet. Please fill in the form by hand.", suggestions: {}, warnings: [], not_read_clearly: [] });
    const { onResult, onClose } = box();
    await pick(new File(["x"], "reg.png", { type: "image/png" }));
    expect(host.querySelector('[role="alert"]')!.textContent).toContain("not set up yet");
    expect(onResult).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
    expect([...host.querySelectorAll("button")].every((b) => !b.disabled)).toBe(true);
  });

  it("a server rejection (e.g. too large) shows its message", async () => {
    vi.mocked(readRegistration).mockRejectedValue(new Error(JSON.stringify({ detail: "The file is too large. The limit is 10 MB." })));
    const { onResult } = box();
    await pick(new File(["x"], "big.pdf", { type: "application/pdf" }));
    expect(host.querySelector('[role="alert"]')!.textContent).toContain("too large");
    expect(onResult).not.toHaveBeenCalled();
  });

  it("a network failure shows a plain message", async () => {
    vi.mocked(readRegistration).mockRejectedValue(new Error("Network error calling /x: Failed to fetch"));
    box();
    await pick(new File(["x"], "reg.jpg", { type: "image/jpeg" }));
    expect(host.querySelector('[role="alert"]')!.textContent).toContain("fill in the form by hand");
  });
});
