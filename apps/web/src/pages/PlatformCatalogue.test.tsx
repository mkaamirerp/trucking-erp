// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { centsToDollars, dollarsToCents } from "../types/platformBilling";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const calls: { path: string; init?: RequestInit }[] = [];
vi.mock("../lib/platformAdminFetch", () => ({
  PlatformAdminUnauthorizedError: class extends Error {},
  platformAdminJson: vi.fn(async (path: string, init?: RequestInit) => {
    calls.push({ path, init });
    if (path === "/platform/billing/catalogue") return { default_trial_days: 14, current_version_id: null, packages: ["BASIC", "PRO", "ENTERPRISE"], versions: [] };
    return {};
  }),
}));
vi.mock("../components/PlatformShellLayout", () => ({ signalPlatformAdminUnauthorized: vi.fn() }));

afterEach(() => { calls.length = 0; document.body.innerHTML = ""; });

function setValue(el: HTMLInputElement, v: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
  setter.call(el, v);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

it("amounts are typed in dollars and stored in cents; bad amounts are refused", () => {
  expect(dollarsToCents("149")).toBe(14900);
  expect(dollarsToCents("$1,249.50")).toBe(124950);
  expect(dollarsToCents("")).toBeNull();
  expect(() => dollarsToCents("12.345")).toThrow();
  expect(() => dollarsToCents("-5")).toThrow();
  expect(centsToDollars(2500)).toBe("25.00");
});

it("with nothing published the owner sees the default trial and can draft the first price list with a trial length", async () => {
  const { default: Page } = await import("./PlatformCataloguePage");
  const host = document.createElement("div"); document.body.appendChild(host);
  const root = createRoot(host);
  await act(async () => { root.render(<MemoryRouter><Page /></MemoryRouter>); });
  expect(host.querySelector("[data-testid=catalogue-none]")!.textContent).toContain("default 14-day trial");

  const first = [...host.querySelectorAll("button")].find((b) => b.textContent === "Create the first price list")!;
  await act(async () => { first.click(); });
  const q = (label: string) => host.querySelector(`[aria-label="${label}"]`) as HTMLInputElement;
  await act(async () => {
    setValue(q("Trial days"), "30");
    setValue(q("BASIC monthly"), "149");
    setValue(q("PRO monthly"), "299.50");
    setValue(q("BASIC trucks"), "5");
  });
  const save = [...host.querySelectorAll("button")].find((b) => b.textContent === "Save as draft")!;
  await act(async () => { save.click(); });
  const post = calls.find((c) => c.path === "/platform/billing/catalogue/versions")!;
  const body = JSON.parse(String(post.init!.body));
  expect(body.trial_days).toBe(30);
  expect(body.lines.map((l: { package_code: string }) => l.package_code)).toEqual(["BASIC", "PRO", "ENTERPRISE"]);
  expect(body.lines[0]).toMatchObject({ monthly_cents: 14900, included_units: 5 });
  expect(body.lines[1].monthly_cents).toBe(29950);
  expect(body.lines[2].monthly_cents).toBeNull();
  act(() => root.unmount());
});
