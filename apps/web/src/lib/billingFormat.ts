import { PAYMENT_METHODS, type OverviewCompany } from "../types/platformBilling";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2027-01-13" or an ISO timestamp -> "Jan 13, 2027". Reads the date part only, so no time-zone shift. */
export function fmtDate(v: string | null | undefined): string {
  if (!v) return "—";
  const [y, m, d] = v.slice(0, 10).split("-").map((x) => parseInt(x, 10));
  if (!y || !m || !d) return v;
  return `${MONTHS[m - 1]} ${d}, ${y}`;
}
export function fmtDateShort(v: string | null | undefined): string {
  if (!v) return "—";
  const [, m, d] = v.slice(0, 10).split("-").map((x) => parseInt(x, 10));
  return `${MONTHS[m - 1]} ${d}`;
}
export function addDays(iso: string, n: number): string {
  const [y, m, d] = iso.slice(0, 10).split("-").map((x) => parseInt(x, 10));
  const t = new Date(Date.UTC(y, m - 1, d + n));
  return t.toISOString().slice(0, 10);
}
export function daysBetween(fromIso: string, toIso: string): number {
  const a = Date.parse(fromIso.slice(0, 10) + "T00:00:00Z"); const b = Date.parse(toIso.slice(0, 10) + "T00:00:00Z");
  return Math.round((b - a) / 86400000);
}
export function methodLabel(m: string | null | undefined): string {
  return PAYMENT_METHODS.find(([v]) => v === m)?.[1] ?? (m ? m.toLowerCase() : "None yet");
}
export function title(s: string | null | undefined): string { return s ? s.charAt(0) + s.slice(1).toLowerCase() : "—"; }

export type Tone = "green" | "amber" | "red" | "sky" | "slate" | "violet";
export const TONE: Record<Tone, string> = {
  green: "bg-emerald-950/70 text-emerald-300 border-emerald-900", amber: "bg-amber-950/60 text-amber-300 border-amber-900",
  red: "bg-red-950/60 text-red-300 border-red-900", sky: "bg-sky-950/70 text-sky-300 border-sky-900",
  slate: "bg-slate-800/70 text-slate-300 border-slate-700", violet: "bg-violet-950/60 text-violet-300 border-violet-900",
};

/** The one place that turns a company's billing state into a badge and the small line under it (same wording on Overview and Account). */
export function stateInfo(c: Pick<OverviewCompany, "state" | "grace_ends_at" | "trial_ends_at" | "review_by" | "cancel_at" | "sub_status">): { label: string; tone: Tone; sub: string } {
  switch (c.state) {
    case "paid":
      return c.cancel_at ? { label: "Cancelling", tone: "slate", sub: `Access ends ${fmtDate(c.cancel_at)}` } : { label: "Active", tone: "green", sub: "" };
    case "past_due": return { label: "Past due", tone: "amber", sub: `Grace ends ${fmtDateShort(c.grace_ends_at)}` };
    case "payment_overdue": return { label: "Restricted", tone: "red", sub: `Read-only since ${fmtDateShort(c.grace_ends_at ? addDays(c.grace_ends_at, 1) : null)}` };
    case "trial": return { label: "Trial", tone: "sky", sub: `Ends ${fmtDateShort(c.trial_ends_at)}` };
    case "trial_expired": return { label: "Trial over", tone: "amber", sub: `Full access until ${fmtDateShort(c.grace_ends_at)}` };
    case "trial_ended": return { label: "Restricted", tone: "red", sub: `Trial ended ${fmtDateShort(c.trial_ends_at)}` };
    case "internal": return { label: "Non-billable", tone: "violet", sub: c.review_by ? `Review by ${fmtDate(c.review_by)}` : "" };
    case "other": return { label: c.sub_status === "CANCELLED" ? "Cancelled" : "Other", tone: "slate", sub: "" };
    default: return { label: "No subscription", tone: "slate", sub: "" };
  }
}
