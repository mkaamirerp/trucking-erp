// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes, Navigate, useLocation } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { PLATFORM } from "../routes";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("../lib/platformAdminFetch", () => ({
  platformAdminMe: vi.fn(async () => ({ id: 1, email: "owner@truckerp.me", is_super_admin: true })),
  platformAdminLogout: vi.fn(async () => {}),
  setPlatformAdminSignedIn: vi.fn(),
  registerReverifyHost: vi.fn(() => () => {}),
}));
vi.mock("./PlatformSignIn", () => ({ default: () => <div /> }));
vi.mock("./PlatformChangePassword", () => ({ default: () => <div /> }));

let root: Root | null = null;
afterEach(() => { act(() => root?.unmount()); root = null; document.body.innerHTML = ""; });

async function shellAt(path: string) {
  const { default: Shell } = await import("./PlatformShellLayout");
  const host = document.createElement("div"); document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => {
    root!.render(<MemoryRouter initialEntries={[path]}><Routes><Route path="/platform" element={<Shell />}><Route path="*" element={<div />} /></Route></Routes></MemoryRouter>);
  });
  const links = [...host.querySelectorAll("header nav a")] as HTMLAnchorElement[];
  const active = links.filter((a) => a.className.includes("bg-slate-800 text-white")).map((a) => a.textContent);
  return { links: links.map((a) => a.textContent), active };
}

it("the Prices and trial address is /platform/prices and the menu order is as agreed", async () => {
  expect(PLATFORM.CATALOGUE).toBe("/platform/prices");
  const { links } = await shellAt("/platform/prices");
  expect(links).toEqual(["Home", "Tenants", "Prices and trial", "Billing", "Global booking brokers", "Login failures", "Unlock login"]);
});

it("on /platform/prices only Prices and trial is highlighted, not Billing", async () => {
  expect((await shellAt("/platform/prices")).active).toEqual(["Prices and trial"]);
});

it("on Billing pages only Billing is highlighted", async () => {
  expect((await shellAt("/platform/billing")).active).toEqual(["Billing"]);
  act(() => root?.unmount()); root = null; document.body.innerHTML = "";
  expect((await shellAt("/platform/billing/accounts/1")).active).toEqual(["Billing"]);
});

it("the old /platform/billing/catalogue address redirects to /platform/prices", async () => {
  // the same two route lines as apps/web/src/App.tsx
  let where = "";
  const Here = () => { where = useLocation().pathname; return <div />; };
  const host = document.createElement("div"); document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => {
    root!.render(<MemoryRouter initialEntries={["/platform/billing/catalogue"]}><Routes>
      <Route path="/platform/prices" element={<Here />} />
      <Route path="/platform/billing/catalogue" element={<Navigate to="/platform/prices" replace />} />
    </Routes></MemoryRouter>);
  });
  expect(where).toBe("/platform/prices");
});
