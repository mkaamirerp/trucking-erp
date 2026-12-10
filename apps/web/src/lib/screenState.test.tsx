import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it } from "vitest";
import { clearScreenState, useScreenState } from "./screenState";

function mount() {
  const api: { value: string; set: (v: string) => void } = { value: "", set: () => undefined };
  function Probe() {
    const [value, set] = useScreenState("probe.q", "default");
    api.value = value;
    api.set = set;
    return null;
  }
  const root = createRoot(document.createElement("div"));
  act(() => root.render(<Probe />));
  return { api, leave: () => act(() => root.unmount()) };
}

describe("useScreenState", () => {
  it("keeps the value after leaving a screen, and logout clears it", () => {
    const first = mount();
    act(() => first.api.set("reefer"));
    first.leave();

    const back = mount();
    expect(back.api.value).toBe("reefer");
    back.leave();

    clearScreenState();
    const afterLogout = mount();
    expect(afterLogout.api.value).toBe("default");
    afterLogout.leave();
  });
});
