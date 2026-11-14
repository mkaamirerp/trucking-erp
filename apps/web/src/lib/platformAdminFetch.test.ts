import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  hasPlatformAdminCredentials,
  platformAdminFetch,
  platformAdminJson,
  platformAdminLogin,
  platformAdminVerifyCode,
  PlatformAdminHttpError,
  PlatformAdminUnauthorizedError,
  setPlatformAdminSignedIn,
} from "./platformAdminFetch";

describe("platformAdminFetch layer", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    setPlatformAdminSignedIn(false);
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    fetchMock.mockReset();
  });

  it("tracks the signed-in flag and never sends any admin key header", async () => {
    expect(hasPlatformAdminCredentials()).toBe(false);
    setPlatformAdminSignedIn(true);
    expect(hasPlatformAdminCredentials()).toBe(true);
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));

    await platformAdminFetch("/platform/tenants");

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toMatch(/\/api\/v1\/platform\/tenants$/);
    expect(init.credentials).toBe("same-origin");
    const headers = init.headers as Headers;
    expect(headers.get("X-Platform-Admin-Key")).toBeNull();
    expect(headers.get("X-TruckERP-Platform-Admin-Key")).toBeNull();
  });

  it("throws PlatformAdminUnauthorizedError on 401 before reading body", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ detail: "nope" }), { status: 401 }));

    await expect(platformAdminFetch("/platform/tenants")).rejects.toBeInstanceOf(PlatformAdminUnauthorizedError);
  });

  it("platformAdminJson parses JSON on success", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ ok: true }), { status: 200 }));

    const data = await platformAdminJson<{ ok: boolean }>("/platform/tenants");
    expect(data).toEqual({ ok: true });
  });

  it("platformAdminJson throws PlatformAdminHttpError with detail on failure", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Bad thing" }), { status: 400 }));

    await expect(platformAdminJson("/platform/tenants")).rejects.toBeInstanceOf(PlatformAdminHttpError);
  });

  it("login step 1 returns the challenge id; 401 is the generic message; 403 carries the Turnstile site key", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ step: "code_required", challenge_id: "c1" }), { status: 200 }));
    expect(await platformAdminLogin("a@b.c", "pw")).toEqual({ ok: true, challengeId: "c1" });

    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Invalid email or password" }), { status: 401 }));
    expect(await platformAdminLogin("a@b.c", "bad")).toMatchObject({ ok: false, message: "Invalid email or password." });

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: { detail: "Additional verification required.", turnstile_site_key: "sk" } }), { status: 403 }),
    );
    expect(await platformAdminLogin("a@b.c", "pw")).toMatchObject({ ok: false, turnstileSiteKey: "sk" });
  });

  it("verify-code reports a restart when the code budget is used up", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: { detail: "Too many incorrect codes. Sign in again.", reason: "too_many_attempts" } }), { status: 400 }),
    );
    expect(await platformAdminVerifyCode("c1", "123456")).toMatchObject({ ok: false, restart: true });

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: { detail: "Invalid or expired code.", reason: "wrong_code" } }), { status: 400 }),
    );
    expect(await platformAdminVerifyCode("c1", "000000")).toMatchObject({ ok: false, restart: false, message: "Invalid or expired code." });
  });
});
