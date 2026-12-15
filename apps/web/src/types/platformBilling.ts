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
  billing_state: string; grace_ends_at?: string | null; access_through?: string | null;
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
  internal: "internal", trial: "trial", trial_expired: "trial over (grace)", trial_ended: "trial ended: restricted", paid: "paid", past_due: "payment late (grace)", payment_overdue: "payment overdue: restricted", other: "other", none: "no subscription",
};
export function billingStateLabel(state: string): string { return BILLING_STATE_LABEL[state] ?? state; }

export function formatCents(c: number | null | undefined): string {
  if (c == null) return "—";
  return `${c < 0 ? "−" : ""}$${(Math.abs(c) / 100).toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
export type Terms = {
  id: number; package_code: string; billing_interval: "MONTHLY" | "ANNUAL"; base_cents: number; price_source: "CATALOGUE" | "CUSTOM"; units: number; seats: number;
  discount_bps: number; discount_cents: number; tax_rate_bps: number; tax_label: string | null; note: string | null; reason: string; created_by: string; created_at: string;
  discount_total_cents: number; net_cents: number; tax_cents: number; total_cents: number;
};
export type InvoiceLine = { description: string; detail: string | null; qty: number; unit_cents: number; amount_cents: number };
export type InvoiceRow = {
  id: number; invoice_no: string; period_start: string; period_end: string; lines: InvoiceLine[]; subtotal_cents: number; discount_cents: number; tax_cents: number;
  total_cents: number; paid_cents: number; credited_cents: number; tax_label: string | null; due_cents: number; currency: string; status: "ISSUED" | "PAID" | "VOID"; issued_at: string; due_on: string; issued_by: string;
  voided_at: string | null; voided_by: string | null; void_reason: string | null;
};
export type PaymentRow = {
  id: number; kind: "PAYMENT" | "REVERSAL"; method: string; amount_cents: number; received_on: string; payer: string | null; reference: string | null; note: string | null;
  recorded_by: string; created_at: string; reverses_payment_id: number | null; reverse_reason: string | null; reversed_by_id: number | null;
};
export type ManualAccount = {
  tenant_id: number; account_no: string; name: string; slug: string; terms: Terms | null; terms_history: Terms[]; invoices: InvoiceRow[]; payments: PaymentRow[]; balance_due_cents: number;
  credit_cents: number; grace_days: number; subscription: SubscriptionView;
  credit_notes: { id: number; credit_no: string; invoice_no: string | null; amount_cents: number; reason: string; created_by: string; created_at: string }[];
  cancel_at: string | null; activated_at: string | null; customer_since: string | null; last_method: string | null;
  contact: { name: string; email: string; email_verified: boolean; phone: string; address: string | null } | null;
  history: { at: string; action: string; actor: string; detail: Record<string, unknown> | null }[];
  notices: { at: string; kind: string; to: string; subject: string; status: "SENT" | "FAILED"; error: string | null }[];
};
export type Seller = { legal_name: string | null; address: string | null; tax_number: string | null; payment_instructions: string | null; invoice_footer: string | null };
export const PAYMENT_METHODS: [string, string][] = [["ETRANSFER", "Interac e-Transfer"], ["BANK", "Bank transfer"], ["CASH", "Cash"], ["CHEQUE", "Cheque"], ["OTHER", "Other"]];

export type OverviewCompany = {
  tenant_id: number; account_no: string; name: string; slug: string; state: string; package: string | null; interval: string | null; units: number | null; seats: number | null;
  monthly_cents: number; paid_through: string | null; grace_ends_at: string | null; trial_ends_at: string | null; review_by: string | null; balance_cents: number;
  credit_cents: number; pays_by: string | null; cancel_at: string | null; sub_status: string | null;
};
export type QueueItem = { severity: number; kind: string; tenant_id: number | null; account_no: string | null; company: string | null; text: string; cta: string; href: string };
export type BillingSettings = { auto_invoice: boolean; invoice_lead_days: number; default_due_days: number; emails_enabled: boolean; updated_by: string | null; updated_at: string | null };
export type Overview = {
  as_of: string; currency: string;
  kpis: { mrr_healthy_cents: number; mrr_risk_cents: number; mrr_healthy_companies: number; mrr_risk_past_due: number; mrr_risk_restricted: number;
    received_month_cents: number; received_month_entries: number; open_balance_cents: number; open_invoices: number; trials: number };
  aging: { key: string; label: string; companies: string[]; cents: number }[];
  trials: { tenant_id: number; account_no: string; name: string; ends: string; grace_ends: string; state: string; package: string | null; has_terms: boolean }[];
  renewals: { tenant_id: number; account_no: string; name: string; date: string; cancelling: boolean; cents: number; method: string | null }[];
  companies: OverviewCompany[]; counts: Record<string, number>; queue: QueueItem[]; settings: BillingSettings;
};
