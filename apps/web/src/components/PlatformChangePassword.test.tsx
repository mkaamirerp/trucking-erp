// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import PlatformChangePassword from "./PlatformChangePassword";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const change = vi.fn();
vi.mock("../lib/platformAdminFetch", () => ({ platformAdminChangePassword: (...a: unknown[]) => change(...a) }));
afterEach(() => { change.mockReset(); document.body.innerHTML = ""; });

function type(el: HTMLInputElement, v: string) {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(el, v);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

it("refuses short or mismatching passwords locally and sends the change otherwise", async () => {
  const host = document.createElement("div"); document.body.appendChild(host);
  const root = createRoot(host); const done = vi.fn();
  await act(async () => { root.render(<PlatformChangePassword email="ops@truckerp.me" onChanged={done} onSignOut={() => {}} />); });
  const q = (l: string) => host.querySelector(`[aria-label="${l}"]`) as HTMLInputElement;
  const form = host.querySelector("form")!;
  const submit = async () => { await act(async () => { form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })); }); };

  await act(async () => { type(q("Current password"), "temp-pass-1"); type(q("New password"), "short"); type(q("New password again"), "short"); });
  await submit();
  expect(host.textContent).toContain("at least 12 characters"); expect(change).not.toHaveBeenCalled();

  await act(async () => { type(q("New password"), "Granite-Meadow-7731"); type(q("New password again"), "Granite-Meadow-0000"); });
  await submit();
  expect(host.textContent).toContain("do not match"); expect(change).not.toHaveBeenCalled();

  change.mockResolvedValue({ ok: true, me: { id: 1, email: "ops@truckerp.me", is_super_admin: true, must_change_password: false } });
  await act(async () => { type(q("New password again"), "Granite-Meadow-7731"); });
  await submit();
  expect(change).toHaveBeenCalledWith("temp-pass-1", "Granite-Meadow-7731");
  expect(done).toHaveBeenCalled();
  act(() => root.unmount());
});
