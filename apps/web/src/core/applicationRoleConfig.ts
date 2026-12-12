import type { ApplicationRoleConfig } from "../api";

/** Helpers over the role config the server sends with the application (one source: backend APPLICATION_ROLE_FIELDS).
 * With no config (old server, still loading) every helper behaves like today's DRIVER application. */

export function isHidden(rc: ApplicationRoleConfig | null | undefined, key: string): boolean {
  return !!rc && rc.hidden.includes(key);
}

export function roleLabel(rc: ApplicationRoleConfig | null | undefined, key: string, fallback: string): string {
  return rc?.labels?.[key] || fallback;
}

export function licenceClassRequired(rc: ApplicationRoleConfig | null | undefined): boolean {
  return rc ? rc.required.licence_class !== false : true;
}

export function taxIdRequired(rc: ApplicationRoleConfig | null | undefined): boolean {
  return rc ? rc.required.tax_id !== false : true;
}

export function documentSlots(rc: ApplicationRoleConfig | null | undefined) {
  return rc?.documents ?? [];
}
