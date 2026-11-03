/**
 * Derive tenant slug from current hostname.
 *
 * Examples:
 *   truckerp.me            -> null
 *   www.truckerp.me        -> null
 *   apitestjwt5.truckerp.me -> "apitestjwt5"
 *   demo.localhost         -> "demo"
 *   localhost / 127.0.0.1  -> null
 */
export { getTenantSlugFromHost, tenantSlugFromHostname } from "../tenant";
