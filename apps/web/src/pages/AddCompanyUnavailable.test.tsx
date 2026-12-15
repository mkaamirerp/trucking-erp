// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { expect, it } from "vitest";
import AddCompanyUnavailablePage from "./AddCompanyUnavailablePage";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

it("/add-workspace explains that another company is not available yet and offers no form", async () => {
  const host = document.createElement("div"); document.body.appendChild(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(<MemoryRouter initialEntries={["/add-workspace"]}><Routes><Route path="/add-workspace" element={<AddCompanyUnavailablePage />} /></Routes></MemoryRouter>);
  });
  const box = host.querySelector("[data-testid=add-company-unavailable]")!;
  expect(box.textContent).toContain("Adding another company is not available yet");
  expect(box.textContent).toContain("one TruckERP company");
  expect(host.querySelectorAll("input, form").length).toBe(0);
  act(() => root.unmount()); host.remove();
});
