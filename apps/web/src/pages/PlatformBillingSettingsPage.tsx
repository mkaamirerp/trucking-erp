import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import { inputCls, primaryBtn } from "../components/billing/Ui";
import type { BillingSettings } from "../types/platformBilling";

/** What the daily billing job may do by itself. Both switches start OFF. */
export default function PlatformBillingSettingsPage() {
  const [s, setS] = useState<BillingSettings | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    platformAdminJson<BillingSettings>("/platform/billing/settings").then(setS).catch((e) => {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Could not load");
    });
  }, []);
  if (!s) return msg ? <p className="text-sm text-red-400">{msg}</p> : <p className="text-sm text-slate-400">Loading…</p>;
  const save = async () => {
    setBusy(true); setMsg(null);
    try { setS(await platformAdminJson<BillingSettings>("/platform/billing/settings", { method: "PUT", body: JSON.stringify(s) })); setMsg("Saved."); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Could not save");
    } finally { setBusy(false); }
  };
  return (
    <div data-testid="billing-settings" className="max-w-2xl text-sm text-slate-300">
      <Link to={PLATFORM.BILLING} className="text-sky-400 hover:underline">← Billing</Link>
      <h1 className="mt-2 text-xl font-semibold text-white">Invoicing and emails</h1>
      <p className="mt-1 text-slate-400">A daily job can issue invoices and send reminders for you. Both are off until you turn them on. Everything it does appears in each account's billing history.</p>
      <label className="mt-5 flex items-start gap-2"><input type="checkbox" className="mt-1" checked={s.auto_invoice} onChange={(e) => setS({ ...s, auto_invoice: e.target.checked })} aria-label="Issue invoices automatically" />
        <span><strong className="text-white">Issue each next invoice automatically.</strong> For every paying company with an agreed price, the invoice for the next period is created <input className={`mx-1 w-14 ${inputCls}`} value={s.invoice_lead_days} onChange={(e) => setS({ ...s, invoice_lead_days: parseInt(e.target.value || "0", 10) || 0 })} aria-label="Lead days" /> days before the paid period ends. It never issues a new invoice while an earlier one is still unpaid, and never after a scheduled cancellation.</span></label>
      <label className="mt-3 block">Payment is due in <input className={`mx-1 w-14 ${inputCls}`} value={s.default_due_days} onChange={(e) => setS({ ...s, default_due_days: parseInt(e.target.value || "0", 10) || 0 })} aria-label="Due days" /> days after the invoice is issued.</label>
      <label className="mt-5 flex items-start gap-2"><input type="checkbox" className="mt-1" checked={s.emails_enabled} onChange={(e) => setS({ ...s, emails_enabled: e.target.checked })} aria-label="Send emails automatically" />
        <span><strong className="text-white">Email the company automatically.</strong> Invoice (with PDF), receipt, a reminder 3 days before the due date, on the due date and when it is late, a warning 2 days before the workspace becomes read-only, and a notice when it does. For trials: 3 days before the end, when it ends, and a warning before it becomes read-only. Each email is sent once. You can always use Resend invoice by hand, even with this off.</span></label>
      <p className="mt-4 text-xs text-slate-500">Emails go to the company owner's email address. Check Seller and payment details first: they are printed on every invoice and in the "how to pay" text.</p>
      <button type="button" className={`mt-4 ${primaryBtn}`} disabled={busy} onClick={() => void save()}>Save</button>
      {msg ? <p className="mt-2 text-amber-300" role="status">{msg}</p> : null}
      {s.updated_by ? <p className="mt-2 text-xs text-slate-500">Last changed by {s.updated_by}</p> : null}
    </div>
  );
}
