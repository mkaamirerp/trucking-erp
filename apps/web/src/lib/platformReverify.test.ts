import { afterEach, expect, it, vi } from "vitest";
import { isFreshSigninRequired, platformAdminJson, registerReverifyHost } from "./platformAdminFetch";

const FRESH = "For safety, sign out and sign in again (with the emailed code) before this change: your last sign-in was more than 15 minutes ago.";
afterEach(() => vi.restoreAllMocks());

it("recognises only the fresh-sign-in refusal", () => {
  expect(isFreshSigninRequired(403, FRESH)).toBe(true);
  expect(isFreshSigninRequired(403, "Super admin only")).toBe(false);
  expect(isFreshSigninRequired(400, FRESH)).toBe(false);
});

function stubFetch() {
  let n = 0;
  vi.stubGlobal("fetch", vi.fn(async () => {
    n += 1;
    return n === 1 ? new Response(JSON.stringify({ detail: FRESH }), { status: 403 }) : new Response(JSON.stringify({ ok: true, n }), { status: 200 });
  }));
  return () => n;
}

it("after the dialog confirms, the same request is repeated once and succeeds (the page is never left)", async () => {
  const calls = stubFetch();
  const un = registerReverifyHost();
  window.addEventListener("platform-admin-reverify", (e) => (e as CustomEvent).detail.done(true), { once: true });
  await expect(platformAdminJson("/platform/billing/catalogue/versions", { method: "POST", body: "{}" })).resolves.toEqual({ ok: true, n: 2 });
  expect(calls()).toBe(2);
  un();
});

it("if the admin cancels, the original message is raised and nothing is repeated", async () => {
  const calls = stubFetch();
  const un = registerReverifyHost();
  window.addEventListener("platform-admin-reverify", (e) => (e as CustomEvent).detail.done(false), { once: true });
  await expect(platformAdminJson("/platform/billing/catalogue/versions", { method: "POST", body: "{}" })).rejects.toThrow(/sign in again/);
  expect(calls()).toBe(1);
  un();
});

it("with no dialog host (not in the shell) it fails at once with the server message instead of waiting", async () => {
  const calls = stubFetch();
  await expect(platformAdminJson("/x", { method: "POST", body: "{}" })).rejects.toThrow(/sign in again/);
  expect(calls()).toBe(1);
});
