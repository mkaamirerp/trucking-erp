import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { loadRecoveredCompanies, requestCompanyReactivation, type RecoveredCompanies, type RecoveredCompany } from "../api";

/**
 * Returning owner (owner 2026-12-14). Opened from the emailed verification link, so the email is proven before anything is shown.
 * Each company is handled independently. Account status and subscription status are shown separately.
 * Billing actions (pay, invoices, choose plan) do not exist yet and are not offered.
 */
const DOT: Record<string, string> = { Active: "bg-emerald-400", "Setup incomplete": "bg-amber-400", Suspended: "bg-rose-400", Closed: "bg-slate-400" };

function messageOf(err: unknown): string {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try { const d = (JSON.parse(raw) as { detail?: unknown }).detail; if (typeof d === "string") return d; } catch { /* plain text */ }
  return raw.slice(0, 300);
}

export default function ReturningOwnerPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [data, setData] = useState<RecoveredCompanies | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<Record<number, string>>({});
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    if (!token) { setError("This link is incomplete. Request a new verification link from the sign-up page."); return; }
    loadRecoveredCompanies(token).then(setData).catch((e) => setError(messageOf(e)));
  }, [token]);

  const reactivate = async (c: RecoveredCompany) => {
    setBusyId(c.tenant_id);
    try { const r = await requestCompanyReactivation(token, c.tenant_id); setNotice((n) => ({ ...n, [c.tenant_id]: r.message })); }
    catch (e) { setNotice((n) => ({ ...n, [c.tenant_id]: messageOf(e) })); } finally { setBusyId(null); }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        {error ? (
          <>
            <h1 className="text-xl font-semibold">We could not open this page</h1>
            <p className="text-sm text-rose-200" role="alert">{error}</p>
            <Link to="/workspace-intake" className="text-indigo-400 hover:text-indigo-300 text-sm">Back to sign up</Link>
          </>
        ) : !data ? (
          <p className="text-sm text-slate-400">Checking your link…</p>
        ) : (
          <>
            <h1 className="text-xl font-semibold" data-testid="welcome-back">Welcome back{data.first_name ? `, ${data.first_name}` : ""}</h1>
            <p className="text-sm text-slate-300">Your email is verified. Each company below is handled on its own.</p>
            {data.companies.map((c) => (
              <div key={c.tenant_id} className="rounded-xl border border-slate-700 bg-slate-950/60 p-4 space-y-2" data-testid={`company-${c.tenant_id}`}>
                <div className="flex items-center justify-between gap-3 flex-wrap">
                  <p className="font-medium">{c.company}</p>
                  <span className="inline-flex items-center gap-2 text-xs"><span className={`inline-block h-2.5 w-2.5 rounded-full ${DOT[c.account_status] ?? "bg-slate-400"}`} />{c.account_status}</span>
                </div>
                <dl className="grid grid-cols-[auto,1fr] gap-x-4 gap-y-1 text-xs text-slate-300">
                  <dt className="text-slate-500">Workspace</dt><dd>{c.workspace}</dd>
                  <dt className="text-slate-500">Plan</dt><dd>{c.plan ?? "Not set"}</dd>
                  <dt className="text-slate-500">Account status</dt><dd>{c.account_status}</dd>
                  <dt className="text-slate-500">Subscription</dt><dd>{c.subscription_status}</dd>
                </dl>
                <p className="text-xs text-slate-300 leading-relaxed">{c.message}</p>
                {notice[c.tenant_id] ? <p className="text-xs text-emerald-300" role="status">{notice[c.tenant_id]}</p> : null}
                <div className="flex gap-2 flex-wrap">
                  {c.action === "sign_in" && c.login_url ? <a href={c.login_url} className="rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2 text-xs font-semibold text-white">{c.action_label}</a> : null}
                  {c.action === "resume_setup" ? <Link to="/workspace-intake" className="rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2 text-xs font-semibold text-white">{c.action_label}</Link> : null}
                  {c.action === "request_reactivation" ? <button type="button" disabled={busyId === c.tenant_id || !!notice[c.tenant_id]} onClick={() => void reactivate(c)} className="rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-60">{busyId === c.tenant_id ? "Sending…" : c.action_label}</button> : null}
                  {c.action === "contact_support" || c.action === "request_reactivation" ? (
                    data.support_email ? <a href={`mailto:${data.support_email}`} className="rounded-lg border border-slate-600 px-3 py-2 text-xs font-semibold text-slate-200">Contact support</a> : null
                  ) : null}
                </div>
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}
