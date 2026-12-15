import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import type { Seller } from "../types/platformBilling";

const input = "w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-slate-100";

/** Who is selling and how customers pay. Printed on every invoice. Confirm the legal seller and tax number with your accountant. */
export default function PlatformSellerPage() {
  const [s, setS] = useState<Seller | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    platformAdminJson<Seller>("/platform/billing/seller").then(setS).catch((e) => {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Could not load");
    });
  }, []);
  if (!s) return msg ? <p className="text-sm text-red-400">{msg}</p> : <p className="text-sm text-slate-400">Loading…</p>;
  const set = (k: keyof Seller) => (e: { target: { value: string } }) => setS({ ...s, [k]: e.target.value });
  const save = async () => {
    setBusy(true); setMsg(null);
    try { await platformAdminJson("/platform/billing/seller", { method: "PUT", body: JSON.stringify(s) }); setMsg("Saved."); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Could not save");
    } finally { setBusy(false); }
  };
  return (
    <div data-testid="seller-page" className="max-w-xl text-sm text-slate-300">
      <div><Link to={PLATFORM.BILLING} className="text-sky-400 hover:underline">← Billing</Link></div>
      <h1 className="mt-2 text-xl font-semibold text-white tracking-tight">Seller and payment details</h1>
      <p className="mt-1 text-slate-400">Printed on every invoice. Confirm the legal seller name and tax number with your accountant before sending real invoices.</p>
      <label className="mt-4 block">Legal name<input className={input} value={s.legal_name ?? ""} onChange={set("legal_name")} aria-label="Legal name" /></label>
      <label className="mt-3 block">Address<textarea className={input} rows={3} value={s.address ?? ""} onChange={set("address")} aria-label="Address" /></label>
      <label className="mt-3 block">GST/HST or tax number<input className={input} value={s.tax_number ?? ""} onChange={set("tax_number")} aria-label="Tax number" /></label>
      <label className="mt-3 block">How customers pay (e-Transfer address, bank details)<textarea className={input} rows={3} value={s.payment_instructions ?? ""} onChange={set("payment_instructions")} aria-label="Payment instructions" /></label>
      <label className="mt-3 block">Invoice footer<textarea className={input} rows={2} value={s.invoice_footer ?? ""} onChange={set("invoice_footer")} aria-label="Invoice footer" /></label>
      <button type="button" disabled={busy} className="mt-4 rounded bg-sky-700 px-3 py-1 text-white disabled:opacity-50" onClick={() => void save()}>Save</button>
      {msg && <p className="mt-2 text-amber-300" role="status">{msg}</p>}
    </div>
  );
}
