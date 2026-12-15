import { useEffect, useState } from "react";
import { getRecoveryStatus, sendRecoveryRequest, type RecoveryStatus } from "../api";

/** Restricted company (suspended / closed): the signed-in owner sees status and how to get help, never a dead end.
 *  Nothing here reactivates a company; a request goes to TruckERP support. The backend allows no other page for this company. */
export default function AccountRecoveryPage() {
  const [st, setSt] = useState<RecoveryStatus | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<string | null>(null);

  useEffect(() => {
    getRecoveryStatus().then(setSt).catch((e: unknown) => setErr(e instanceof Error ? e.message : "Could not load your company status."));
  }, []);

  async function ask(kind: "review" | "reactivation" | "plan" | "payment") {
    setBusy(true);
    setErr(null);
    try {
      setSent((await sendRecoveryRequest(kind)).message);
    } catch (e: unknown) {
      let msg = "Could not send your request. Try again, or contact support.";
      if (e instanceof Error) {
        try { msg = (JSON.parse(e.message) as { detail?: string }).detail ?? msg; } catch { msg = e.message || msg; }
      }
      setErr(msg);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-4" data-testid="account-recovery">
        <h1 className="text-xl font-semibold">{st ? st.company : "Your company"}</h1>
        {st ? (
          <>
            <p className="text-sm" data-testid="recovery-status">Status: <span className="font-semibold">{st.general_status}</span></p>
            <p className="text-sm text-slate-300">{st.message}</p>
            {sent ? (
              <p className="text-sm text-emerald-300" data-testid="recovery-request-sent">{sent}</p>
            ) : (
              st.actions.filter((a) => a.kind !== "setup").map((a) => (
                <button key={a.kind} type="button" disabled={busy} onClick={() => void ask(a.kind as "review" | "reactivation" | "plan" | "payment")}
                  className="rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" data-testid="recovery-action">
                  {busy ? "Sending…" : a.label}
                </button>
              ))
            )}
            <p className="text-xs text-slate-400" data-testid="recovery-billing">{st.billing_guidance}</p>
            <p className="text-xs text-slate-400">
              Need help now? Contact TruckERP support at <a className="underline" href={`mailto:${st.support_email}`}>{st.support_email}</a>
              {st.support_phone ? <> or {st.support_phone}</> : null}. Your records are kept; nothing is deleted or changed by signing in.
            </p>
          </>
        ) : err ? (
          <p className="text-sm text-red-300">{err}</p>
        ) : (
          <p className="text-sm text-slate-400">Loading…</p>
        )}
        {st && err ? <p className="text-sm text-red-300">{err}</p> : null}
      </div>
    </div>
  );
}
