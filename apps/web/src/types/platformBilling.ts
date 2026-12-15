export type PriceLine = {
  package_code: string;
  offered: boolean;
  monthly_cents: number | null;
  annual_cents: number | null;
  included_units: number;
  included_seats: number;
  extra_unit_cents: number | null;
  extra_seat_cents: number | null;
};
export type CatalogueVersion = {
  id: number; version_no: number; status: "DRAFT" | "PUBLISHED" | "RETIRED"; currency: string; trial_days: number;
  note: string | null; created_by: string; created_at: string; published_by: string | null; published_at: string | null;
  publish_reason: string | null; retired_at: string | null; lines: PriceLine[];
};
export type CatalogueList = { default_trial_days: number; current_version_id: number | null; packages: string[]; versions: CatalogueVersion[] };
export type Grant = {
  id: number; kind: string; reason: string; starts_at: string; review_by: string; granted_by: string;
  revoked_at: string | null; revoked_by: string | null; revoke_reason: string | null;
};
export type SubscriptionView = {
  exists: boolean; status: string | null; package_code: string | null; trial_started_at: string | null; trial_ends_at: string | null;
  trial_days_left: number | null; trial_expired: boolean; catalogue_version_id: number | null;
  internal_grant: { id: number; kind: string; reason: string; review_by: string; review_overdue: boolean } | null;
  billing_state: string; grace_ends_at?: string | null;
};
export type TenantBilling = {
  tenant_id: number; account_no: string; name: string; slug: string;
  subscription: SubscriptionView; grants: Grant[];
  audit: { action: string; actor: string; detail: string | null; created_at: string }[];
};

/** "123.45" | "" -> cents | null; throws on bad input. */
export function dollarsToCents(v: string): number | null {
  const t = v.trim().replace(/[$,\s]/g, "");
  if (t === "") return null;
  if (!/^\d+(\.\d{1,2})?$/.test(t)) throw new Error(`"${v}" is not an amount like 149 or 149.50`);
  return Math.round(parseFloat(t) * 100);
}
export function centsToDollars(c: number | null): string {
  return c == null ? "" : (c / 100).toFixed(2);
}

export type BillingAccountRow = { tenant_id: number; account_no: string; name: string; slug: string; subscription: SubscriptionView };

/** Short billing state labels used on the tenant page line and in Billing → Overview. */
export const BILLING_STATE_LABEL: Record<string, string> = {
  internal: "internal", trial: "trial", trial_expired: "trial over (grace)", trial_ended: "trial ended: restricted", paid: "paid", other: "other", none: "no subscription",
};
export function billingStateLabel(state: string): string { return BILLING_STATE_LABEL[state] ?? state; }
