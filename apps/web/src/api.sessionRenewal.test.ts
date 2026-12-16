import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchWithTenant } from "./api";

const res = (status: number) => ({ status, ok: status < 400 }) as Response;
const stub = (...statuses: number[]) => {
  const f = vi.fn();
  statuses.forEach((s) => f.mockResolvedValueOnce(res(s)));
  vi.stubGlobal("fetch", f);
  return f;
};

afterEach(() => vi.unstubAllGlobals());

describe("expired sign-in", () => {
  it("renews once and resends the same upload", async () => {
    const f = stub(401, 200, 200);
    const body = new FormData();
    const out = await fetchWithTenant("/api/v1/trucks/registration-read", { method: "POST", body });
    expect(out.status).toBe(200);
    expect(f.mock.calls.map((c) => c[0])).toEqual(["/api/v1/trucks/registration-read", "/api/v1/auth/refresh", "/api/v1/trucks/registration-read"]);
    expect(f.mock.calls[2][1].body).toBe(body);
  });

  it("returns the 401 when the sign-in cannot be renewed", async () => {
    const f = stub(401, 401);
    expect((await fetchWithTenant("/api/v1/trucks")).status).toBe(401);
    expect(f).toHaveBeenCalledTimes(2);
  });

  it("leaves sign-in routes alone", async () => {
    const f = stub(401);
    expect((await fetchWithTenant("/api/v1/auth/login", { method: "POST" })).status).toBe(401);
    expect(f).toHaveBeenCalledTimes(1);
  });
});
