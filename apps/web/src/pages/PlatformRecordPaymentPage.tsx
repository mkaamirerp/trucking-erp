import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import { dollarsToCents, formatCents, PAYMENT_METHODS, type ManualAccount, type Overview } from "../types/platformBilling";
import { addDays, fmtDate } from "../lib/billingFormat";
import { Card, ghostBtn, inputCls, primaryBtn, Row } from "../components/billing/Ui";

const newKey = () => (globalThis.crypto?.randomUUID?.() ?? `k${Date.now()}${Math.random().toString(16).slice(2)}`).replace(/-/g, "");
type Done = { allocated: number; credit: number; receipt: string | null; dupRef: boolean; account: string; tenantId: number };

/** Record money actually received (owner 2026-12-15; follows the approved Billing mockup: 1 Company, 2 How it was paid, 3 Applied oldest first, 4 Confirm). */
export default function PlatformRecordPaymentPage() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  const [companies, setCompanies] = useState<Overview["companies"] | null>(null);
  const [tenantId, setTenantId] = useState<number | null>(params.get("tenant") ? parseInt(params.get("tenant")!, 10) : null);
  const [a, setA] = useState<ManualAccount | null>(null);
  const [method, setMethod] = useState("ETRANSFER"); const [amount, setAmount] = useState(""); const [recv, setRecv] = useState(new Date().toISOString().slice(0, 10));
  const [payer, setPayer] = useState(""); const [ref, setRef] = useState(""); const [note, setNote] = useState("");
  const [checked, setChecked] = useState(false); const [receipt, setReceipt] = useState(true);
  const [key, setKey] = useState(newKey()); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [done, setDone] = useState<Done | null>(null);

  const guard = (e: unknown, fallback: string) => {
    if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
    setErr(e instanceof Error ? e.message : fallback);
  };
  useEffect(() => {
    platformAdminJson<Overview>("/platform/billing/overview").then((o) => setCompanies(o.companies.filter((c) => c.state !== "internal"))).catch((e) => guard(e, "Could not load companies"));
  }, []);
  useEffect(() => {
    setA(null);
    if (tenantId == null) return;
    platformAdminJson<ManualAccount>(`/platform/billing/tenants/${tenantId}/account`).then((d) => { setA(d); setKey(newKey()); }).catch((e) => guard(e, "Could not load the account"));
  }, [tenantId]);

  const cents = useMemo(() => { try { return dollarsToCents(amount) ?? 0; } catch { return -1; } }, [amount]);
  const open = useMemo(() => (a ? a.invoices.filter((i) => i.status === "ISSUED" && i.due_cents > 0).sort((x, y) => x.period_start.localeCompare(y.period_start)) : []), [a]);
  const preview = useMemo(() => {
    let left = Math.max(0, cents) + (a?.credit_cents ?? 0) * 0;      // existing credit is spent by the server automatically on invoices; shown separately
    const lines = open.map((i) => { const take = Math.min(i.due_cents, left); left -= take; return { inv: i, take }; });
    const applied = lines.reduce((s, l) => s + l.take, 0);
    const settled = lines.filter((l) => l.take === l.inv.due_cents);
    const paidEnds = [...(a?.invoices.filter((i) => i.status === "PAID").map((i) => i.period_end) ?? []), ...settled.map((l) => l.inv.period_end)].sort();
    return { lines, applied, credit: left, stillDue: (a?.balance_due_cents ?? 0) - applied, through: paidEnds.length ? paidEnds[paidEnds.length - 1] : null, firstOpenUnpaid: open.find((i) => !settled.some((l) => l.inv.id === i.id)) };
  }, [cents, open, a]);

  const sel = companies?.find((c) => c.tenant_id === tenantId);
  const canPost = !!a && cents > 0 && checked && !busy;
  const post = async () => {
    if (!a || !canPost) return;
    setBusy(true); setErr(null);
    try {
      const r = await platformAdminJson<{ allocated_cents: number; credit_cents: number; duplicate_reference?: boolean; duplicate_submit?: boolean; receipt_email?: string }>(`/platform/billing/tenants/${a.tenant_id}/payments`, {
        method: "POST", body: JSON.stringify({ method, amount_cents: cents, received_on: recv, payer: payer || null, reference: ref || null, note: note || null, idempotency_key: key, email_receipt: receipt && !!a.contact?.email }) });
      setDone({ allocated: r.allocated_cents ?? 0, credit: r.credit_cents ?? 0, receipt: r.receipt_email ?? null, dupRef: !!r.duplicate_reference, account: a.account_no, tenantId: a.tenant_id });
    } catch (e) { guard(e, "Could not record the payment"); } finally { setBusy(false); }
  };

  if (done) {
    return (
      <div data-testid="payment-done" className="max-w-xl text-sm text-slate-300">
        <h1 className="text-2xl font-semibold text-white">Payment recorded</h1>
        <p className="mt-3">{formatCents(done.allocated)} was applied to invoices{done.credit ? `, and ${formatCents(done.credit)} is held as credit for the next invoice` : ""}.</p>
        {done.dupRef ? <p className="mt-2 text-amber-300">Note: this bank reference was used on an earlier payment for this company. Check it is not a double entry.</p> : null}
        {done.receipt ? <p className="mt-2">{done.receipt === "sent" ? "A receipt was emailed to the company." : done.receipt === "no_contact" ? "No receipt sent: the company has no owner email." : "The receipt email could not be sent; it is listed on the account."}</p> : null}
        <p className="mt-4 flex gap-3"><Link className={primaryBtn} to={PLATFORM.BILLING_ACCOUNT(done.tenantId)}>Open account {done.account}</Link><button type="button" className={ghostBtn} onClick={() => nav(PLATFORM.BILLING)}>Back to Billing</button></p>
      </div>
    );
  }
  const step = "mt-6 text-xs font-medium uppercase tracking-wider text-slate-400";
  return (
    <div data-testid="record-payment" className="text-sm text-slate-300">
      <Link to={a ? PLATFORM.BILLING_ACCOUNT(a.tenant_id) : PLATFORM.BILLING} className="text-sky-400 hover:underline">← Back</Link>
      <h1 className="mt-2 text-2xl font-semibold text-white">Record payment</h1>
      <p className="mt-1 text-slate-400">Money you actually received outside a card processor. Card numbers are never typed here.</p>
      {err ? <p className="mt-3 text-red-400" role="alert">{err}</p> : null}
      <div className="mt-2 grid grid-cols-1 gap-8 lg:grid-cols-[1fr_22rem]">
        <div>
          <p className={step}>1 · Company</p>
          <select className={`mt-1 w-full ${inputCls}`} value={tenantId ?? ""} aria-label="Company" onChange={(e) => setTenantId(e.target.value ? parseInt(e.target.value, 10) : null)}>
            <option value="">Choose a company…</option>
            {companies?.map((c) => <option key={c.tenant_id} value={c.tenant_id}>{c.account_no} · {c.name}{c.balance_cents ? ` · balance ${formatCents(c.balance_cents)}` : ""}</option>)}
          </select>
          {sel && sel.balance_cents === 0 && a ? <p className="mt-1 text-amber-300">This company has nothing due. The money will be held as credit for its next invoice.</p> : null}

          <p className={step}>2 · How it was paid</p>
          <div className="mt-1 flex flex-wrap gap-2" role="group" aria-label="Payment method">
            {PAYMENT_METHODS.map(([v, l]) => <button key={v} type="button" aria-pressed={method === v} onClick={() => setMethod(v)}
              className={`rounded border px-3 py-1.5 ${method === v ? "border-indigo-500 bg-indigo-950/70 text-white" : "border-slate-700 hover:bg-slate-900"}`}>{l}</button>)}
          </div>
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label>Amount received (CAD)<input className={`mt-1 w-full text-lg font-semibold ${inputCls}`} inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder={a && a.balance_due_cents ? (a.balance_due_cents / 100).toFixed(2) : "0.00"} aria-label="Amount received" /></label>
            <label>Deposited on<input type="date" className={`mt-1 w-full ${inputCls}`} value={recv} onChange={(e) => setRecv(e.target.value)} aria-label="Received on" /></label>
            <label>Payer as shown<input className={`mt-1 w-full ${inputCls}`} value={payer} onChange={(e) => setPayer(e.target.value)} aria-label="Payer" /></label>
            <label>Bank or Interac reference<input className={`mt-1 w-full ${inputCls}`} value={ref} onChange={(e) => setRef(e.target.value)} aria-label="Reference" /></label>
          </div>
          <label className="mt-3 block">Internal note<input className={`mt-1 w-full ${inputCls}`} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Visible to Platform operators only" aria-label="Payment note" /></label>

          <p className={step}>3 · Applied to invoices, oldest first</p>
          {!a ? <p className="mt-1 text-slate-400">Choose a company to see its open invoices.</p> : open.length === 0 ? <p className="mt-1 rounded border border-slate-800 p-3 text-slate-400">No open invoices.</p> : (
            <table className="mt-1 w-full overflow-hidden rounded-lg border border-slate-800 text-left" data-testid="allocation">
              <thead className="bg-slate-900/70 text-slate-400"><tr><th className="px-3 py-2 font-normal">Invoice</th><th className="px-3 py-2 font-normal">Period</th><th className="px-3 py-2 text-right font-normal">Due</th><th className="px-3 py-2 text-right font-normal">Apply</th></tr></thead>
              <tbody className="divide-y divide-slate-800">{preview.lines.map(({ inv, take }) => (
                <tr key={inv.id}><td className="px-3 py-2">{inv.invoice_no}</td><td className="px-3 py-2">{fmtDate(inv.period_start)} – {fmtDate(addDays(inv.period_end, -1))}</td>
                  <td className="px-3 py-2 text-right">{formatCents(inv.due_cents)}</td><td className="px-3 py-2 text-right font-semibold text-white">{formatCents(take)}</td></tr>))}</tbody>
            </table>)}

          <p className={step}>4 · Confirm</p>
          <label className="mt-1 flex items-start gap-2"><input type="checkbox" className="mt-1" checked={checked} onChange={(e) => setChecked(e.target.checked)} aria-label="Confirm money arrived" />
            <span>I checked the TruckERP bank account (or counted the cash) and {cents > 0 ? formatCents(cents) : "this amount"} has arrived.</span></label>
          {a?.contact?.email ? (
            <label className="mt-2 flex items-start gap-2"><input type="checkbox" className="mt-1" checked={receipt} onChange={(e) => setReceipt(e.target.checked)} aria-label="Email receipt" />
              <span>Email a receipt to {a.contact.email}</span></label>) : a ? <p className="mt-2 text-amber-300">No owner email on file, so no receipt can be sent.</p> : null}
          <div className="mt-4 flex items-center gap-3">
            <button type="button" className={primaryBtn} disabled={!canPost} onClick={() => void post()}>{cents > 0 ? `Post payment ${formatCents(cents)}` : "Post payment"}</button>
            {cents === -1 ? <span className="text-red-400">Enter an amount like 190.97</span> : null}
          </div>
          <p className="mt-2 text-xs text-slate-500">Posting is final. A mistake is fixed with a reversal, never an edit. If your Platform sign-in is more than 15 minutes old you will be asked to confirm it first, and your entries stay on this page.</p>
        </div>

        <aside>
          <Card title="Preview">
            <Row k="Opening balance">{formatCents(a?.balance_due_cents ?? 0)}</Row>
            <Row k="This payment"><strong>{formatCents(Math.max(0, cents))}</strong></Row>
            <Row k="Applied to invoices">{formatCents(preview.applied)}</Row>
            <Row k="Still due"><span className={preview.stillDue > 0 ? "text-amber-300" : "text-emerald-300"}>{formatCents(Math.max(0, preview.stillDue))}</span></Row>
            <Row k="New credit">{formatCents(preview.credit)}</Row>
            {a ? (
              <div className="mt-3 rounded border border-emerald-900/70 bg-emerald-950/30 p-3 text-emerald-200">
                <p className="text-xs uppercase tracking-wider">Access after posting</p>
                {cents > 0 && preview.through ? <p className="mt-1"><strong>Paid through {fmtDate(preview.through)}</strong>{a.subscription.billing_state === "past_due" || a.subscription.billing_state === "payment_overdue" ? <span className="block">Grace ends now and the warning disappears for the company.</span> : null}</p>
                  : <p className="mt-1">{cents > 0 ? "No invoice is fully paid yet, so the access date does not change." : "Enter an amount to see the result."}</p>}
              </div>) : null}
            {a?.contact?.email ? <p className="mt-3 text-slate-400"><strong className="text-slate-200">Document:</strong> receipt emailed to {a.contact.email}.</p> : null}
          </Card>
        </aside>
      </div>
    </div>
  );
}
