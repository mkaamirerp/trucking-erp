/**
 * Extract tenant slug from hostname
 * Examples:
 * - demo.truckerp.me -> demo
 * - demo.localhost -> demo (local Vite dev)
 * - truckerp.me -> null (main domain)
 * - www.truckerp.me -> null (reserved)
 * - localhost -> null
 */

const TENANT_SLUG_RE = /^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$/;
const RESERVED_SUBDOMAINS = new Set(["www", "api", "app"]);

function isPlainLocalDevHost(hostname: string): boolean {
  return (
    hostname === "localhost" ||
    hostname === "127.0.0.1" ||
    hostname.startsWith("192.168.") ||
    hostname.startsWith("10.")
  );
}

function tenantSlugFromSubdomain(sub: string): string | null {
  if (!sub || sub.includes(".")) return null;
  if (RESERVED_SUBDOMAINS.has(sub)) return null;
  if (!TENANT_SLUG_RE.test(sub)) return null;
  return sub;
}

/** Pure hostname → tenant slug (for tests and getTenantSlugFromHost). */
export function tenantSlugFromHostname(hostname: string): string | null {
  const host = hostname.toLowerCase().trim();
  if (isPlainLocalDevHost(host)) return null;

  if (host.endsWith(".localhost")) {
    const sub = host.slice(0, -".localhost".length);
    return tenantSlugFromSubdomain(sub);
  }

  const base = "truckerp.me";
  if (host === base) return null;
  if (!host.endsWith("." + base)) return null;

  const sub = host.slice(0, -(base.length + 1));
  return tenantSlugFromSubdomain(sub);
}

export function getTenantSlugFromHost(): string | null {
  if (typeof window === "undefined") return null;
  return tenantSlugFromHostname(window.location.hostname);
}

/**
 * Origin where `/platform` works (apex hostname). On workspace hosts like `demo.truckerp.me`,
 * the control plane is served from the bare domain (same pattern as {@link getTenantSlugFromHost}).
 */
export function getControlPlaneBaseUrl(): string {
  if (typeof window === "undefined") {
    return "";
  }
  const { protocol, hostname } = window.location;
  const hostLower = hostname.toLowerCase();
  const base = "truckerp.me";
  const suffix = "." + base;
  if (hostLower.endsWith(suffix)) {
    const sub = hostLower.slice(0, -suffix.length);
    if (sub && sub !== "www" && sub !== "api" && sub !== "app") {
      return `${protocol}//${base}`;
    }
  }
  return `${protocol}//${hostname}`;
}
