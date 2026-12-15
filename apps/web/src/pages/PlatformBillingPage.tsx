import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import { billingStateLabel, type BillingAccountRow } from "../types/platformBilling";

/** Trial end for a company on trial, the review date for an internal grant, else nothing. */
function dateCell(r: BillingAccountRow): string {
  const s = r.subscription;
  if (s.internal_grant) return `review by ${s.internal_grant.review_by}`;
  if (s.trial_ends_at) return s.trial_ends_at.slice(0, 10);
  return "—";
}

export default function PlatformBillingPage() {
  const [rows, setRows] = useState<BillingAccountRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    platformAdminJson<BillingAccountRow[]>("/platform/billing/accounts")
      .then((d) => { setRows(Array.isArray(d) ? d : []); setError(null); })
      .catch((e) => {
        if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
        setError(e instanceof Error ? e.message : "Failed to load billing accounts");
      });
  }, []);

  return (
    <div data-testid="platform-billing">
      <h1 className="text-xl font-semibold text-white tracking-tight">Billing</h1>
      <div className="mt-3 border-b border-slate-800 text-sm">
        <span className="inline-block border-b-2 border-sky-500 px-1 pb-2 text-white">Overview</span>
        <Link className="ml-6 inline-block px-1 pb-2 text-sky-400 hover:underline" to={PLATFORM.BILLING_SELLER}>Seller and payment details</Link>
      </div>
      {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}
      {!rows && !error ? <p className="mt-6 text-sm text-slate-400">Loading…</p> : null}
      {rows && rows.length === 0 ? <p className="mt-6 text-sm text-slate-400">No companies.</p> : null}
      {rows && rows.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-lg border border-slate-800">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-900/80 text-slate-400">
              <tr>
                <th className="px-3 py-2 font-medium">Account</th>
                <th className="px-3 py-2 font-medium">Company</th>
                <th className="px-3 py-2 font-medium">Package chosen at signup</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Trial ends or grant review date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {rows.map((r) => (
                <tr key={r.tenant_id} className="hover:bg-slate-900/40">
                  <td className="px-3 py-2">
                    <Link className="text-sky-400 hover:underline whitespace-nowrap" to={PLATFORM.BILLING_ACCOUNT(r.tenant_id)}>{r.account_no}</Link>
                  </td>
                  <td className="px-3 py-2 text-slate-300">{r.name}</td>
                  <td className="px-3 py-2 text-slate-300">{r.subscription.package_code ?? "not recorded"}</td>
                  <td className="px-3 py-2 text-slate-300">{billingStateLabel(r.subscription.billing_state)}</td>
                  <td className="px-3 py-2 text-slate-300 whitespace-nowrap">{dateCell(r)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
