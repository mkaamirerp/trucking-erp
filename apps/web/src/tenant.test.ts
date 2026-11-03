import { describe, expect, it } from "vitest";
import { tenantSlugFromHostname } from "./tenant";

describe("tenantSlugFromHostname", () => {
  it("parses demo.truckerp.me", () => {
    expect(tenantSlugFromHostname("demo.truckerp.me")).toBe("demo");
  });

  it("parses demo.localhost", () => {
    expect(tenantSlugFromHostname("demo.localhost")).toBe("demo");
  });

  it("treats plain localhost as no tenant", () => {
    expect(tenantSlugFromHostname("localhost")).toBeNull();
    expect(tenantSlugFromHostname("127.0.0.1")).toBeNull();
  });

  it("rejects apex and reserved hosts", () => {
    expect(tenantSlugFromHostname("truckerp.me")).toBeNull();
    expect(tenantSlugFromHostname("www.truckerp.me")).toBeNull();
    expect(tenantSlugFromHostname("api.localhost")).toBeNull();
  });
});
