import { useCallback, useEffect, useState } from "react";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "./PlatformShellLayout";
import type { TenantBilling } from "../types/platformBilling";

const STATE: Record<string, string> = {
  internal: "Internal company: not billed", trial: "On free trial", trial_expired: "Trial is over: in the grace period, full access until the date below", trial_ended: "Trial ended: the company can only ask about a plan until it is paid or exempted",
  paid: "Paid", other: "Other", none: "No subscription record",
};

function inAYear(): string { const d = new Date(); d.setFullYear(d.getFullYear() + 1); d.setDate(d.getDate() - 1); return d.toISOString().slice(0, 10); }

export default function PlatformTenantBillingPanel(
  { tenantId, onLoaded, grantOnly = false }: { tenantId: number; onLoaded?: (b: TenantBilling) => void; grantOnly?: boolean }) {
  const [b, setB] = useState<TenantBilling | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState("");
  const [reviewBy, setReviewBy] = useState(inAYear());
  const [revokeReason, setRevokeReason] = useState("");

  const load = useCallback(async () => {
    try {
      const d = await platformAdminJson<TenantBilling>(`/platform/billing/tenants/${tenantId}`);
      setB(d); onLoaded?.(d);
    }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Failed to load billing");
    }
  }, [tenantId, onLoaded]);
  useEffect(() => { void load(); }, [load]);

  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await fn(); setMsg(ok); await load(); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Request failed");
    } finally { setBusy(false); }
  };

  if (!b) return msg ? <p className="text-sm text-red-400">{msg}</p> : null;
  const s = b.subscription;
  const active = b.grants.find((g) => !g.revoked_at);
  return (
    <section className="mt-6 rounded border border-slate-800 p-4 text-sm text-slate-300" data-testid="tenant-billing">
      {grantOnly ? null : (<>
        <h2 className="font-medium text-white">Subscription</h2>
        <p className="mt-1" data-testid="billing-state">{STATE[s.billing_state] ?? s.billing_state}</p>
        <ul className="mt-1 text-slate-400">
          <li>Package chosen at signup: {s.package_code ?? "not recorded"}</li>
          <li>Trial: {s.trial_started_at ? s.trial_started_at.slice(0, 10) : "start not recorded"} to {s.trial_ends_at ? s.trial_ends_at.slice(0, 10) : "—"}
            {s.trial_days_left != null && !s.internal_grant ? ` (${s.trial_days_left} days left)` : ""}
            {s.grace_ends_at && !s.internal_grant ? `; full access until ${s.grace_ends_at.slice(0, 10)} (grace period)` : ""}</li>
        </ul>
      </>)}

      <h3 className={`${grantOnly ? "" : "mt-4 "}font-medium text-white`}>Internal non-billable grant</h3>
      {active ? (
        <div className="mt-1">
          <p>Active since {active.starts_at.slice(0, 10)} · review by {active.review_by}{s.internal_grant?.review_overdue ? " (review overdue)" : ""} · by {active.granted_by}</p>
          <p className="text-slate-400">Reason: {active.reason}</p>
          <div className="mt-2 flex gap-2">
            <input className="w-80 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-slate-100" placeholder="Reason for revoking (required)"
              value={revokeReason} onChange={(e) => setRevokeReason(e.target.value)} aria-label="Revoke reason" />
            <button type="button" disabled={busy || revokeReason.trim().length < 5} className="rounded bg-red-800 px-3 py-1 text-white disabled:opacity-50"
              onClick={() => void run(() => platformAdminJson(`/platform/billing/tenants/${tenantId}/grants/${active.id}/revoke`, { method: "POST", body: JSON.stringify({ reason: revokeReason }) }), "Grant revoked.")}>Revoke</button>
          </div>
        </div>
      ) : (
        <div className="mt-1 space-y-2">
          <p className="text-slate-400">For TruckERP's own companies (Demo, training). The company is never charged and its trial clock does not apply. Reviewed at least yearly.</p>
          <input className="w-96 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-slate-100" placeholder="Reason (required)" value={reason}
            onChange={(e) => setReason(e.target.value)} aria-label="Grant reason" />
          <label className="block">Review by <input type="date" className="ml-2 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-slate-100"
            value={reviewBy} onChange={(e) => setReviewBy(e.target.value)} aria-label="Review by" /></label>
          <button type="button" disabled={busy || reason.trim().length < 5} className="rounded bg-sky-700 px-3 py-1 text-white disabled:opacity-50"
            onClick={() => void run(() => platformAdminJson(`/platform/billing/tenants/${tenantId}/grants`, { method: "POST", body: JSON.stringify({ kind: "INTERNAL_NON_BILLABLE", reason, review_by: reviewBy }) }), "Grant added.")}>Add grant</button>
        </div>
      )}
      {b.grants.filter((g) => g.revoked_at).map((g) => (
        <p key={g.id} className="mt-1 text-xs text-slate-500">Revoked {g.revoked_at?.slice(0, 10)} by {g.revoked_by}: {g.revoke_reason}</p>
      ))}
      {msg && <p className="mt-2 text-amber-300">{msg}</p>}

      {!grantOnly && b.audit.length > 0 && (<>
        <h3 className="mt-4 font-medium text-white">Billing history</h3>
        <ul className="mt-1 text-xs text-slate-400">{b.audit.map((a, i) => <li key={i}>{a.created_at.slice(0, 16).replace("T", " ")} · {a.action} · {a.actor}</li>)}</ul>
      </>)}
    </section>
  );
}
