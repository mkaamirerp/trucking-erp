import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "./PlatformShellLayout";
import { dollarsToCents, formatCents, PAYMENT_METHODS, type ManualAccount } from "../types/platformBilling";

const input = "rounded border border-slate-700 bg-slate-900 px-2 py-1 text-slate-100";
const btn = "rounded bg-sky-700 px-3 py-1 text-white disabled:opacity-50";
const today = () => new Date().toISOString().slice(0, 10);
const newKey = () => (globalThis.crypto?.randomUUID?.() ?? `k${Date.now()}${Math.random().toString(16).slice(2)}`).replace(/-/g, "");

type Quote = { base_cents: number; discount_cents: number; net_cents: number; tax_cents: number; total_cents: number; price_source: string };

/** Manual billing on one company's account page (owner 2026-12-15): agreement, activate, extend trial, invoices, payments. */
export default function PlatformManualBillingPanel({ tenantId }: { tenantId: number }) {
  const [a, setA] = useState<ManualAccount | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  // agreement form
  const [pkg, setPkg] = useState("BASIC"); const [interval, setInterval_] = useState("MONTHLY"); const [units, setUnits] = useState("3"); const [seats, setSeats] = useState("2");
  const [custom, setCustom] = useState(""); const [discPct, setDiscPct] = useState("0"); const [discAmt, setDiscAmt] = useState(""); const [tax, setTax] = useState("0");
  const [note, setNote] = useState(""); const [reason, setReason] = useState(""); const [quote, setQuote] = useState<Quote | null>(null);
  // other forms
  const [dueDays, setDueDays] = useState("7"); const [days, setDays] = useState("14"); const [why, setWhy] = useState("");
  const [method, setMethod] = useState("ETRANSFER"); const [amount, setAmount] = useState(""); const [recv, setRecv] = useState(today()); const [payer, setPayer] = useState("");
  const [ref, setRef] = useState(""); const [pnote, setPnote] = useState(""); const [key, setKey] = useState(newKey());

  const load = useCallback(async () => {
    try {
      const d = await platformAdminJson<ManualAccount>(`/platform/billing/tenants/${tenantId}/account`);
      setA(d);
      if (d.terms) {
        const t = d.terms;
        setPkg(t.package_code); setInterval_(t.billing_interval); setUnits(String(t.units)); setSeats(String(t.seats));
        setCustom(t.price_source === "CUSTOM" ? (t.base_cents / 100).toFixed(2) : ""); setDiscPct(String(t.discount_bps / 100));
        setDiscAmt(t.discount_cents ? (t.discount_cents / 100).toFixed(2) : ""); setTax(String(t.tax_rate_bps / 100)); setNote(t.note ?? "");
      }
    } catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Failed to load");
    }
  }, [tenantId]);
  useEffect(() => { void load(); }, [load]);

  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => {
    setBusy(true); setMsg(null);
    try { await fn(); if (ok) setMsg(ok); after?.(); await load(); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Request failed");
    } finally { setBusy(false); }
  };
  const post = (path: string, body: unknown) => platformAdminJson(`/platform/billing${path}`, { method: "POST", body: JSON.stringify(body) });

  const termsBody = () => ({
    package_code: pkg, billing_interval: interval, units: parseInt(units || "0", 10), seats: parseInt(seats || "0", 10), custom_price_cents: dollarsToCents(custom),
    discount_percent: parseFloat(discPct || "0"), discount_cents: dollarsToCents(discAmt) ?? 0, tax_rate_percent: parseFloat(tax || "0"), note: note || null, reason,
  });
  const showQuote = () => run(async () => { setQuote(await platformAdminJson<Quote>(`/platform/billing/tenants/${tenantId}/quote`, { method: "POST", body: JSON.stringify(termsBody()) })); }, "Price calculated (not saved).");

  if (!a) return msg ? <p className="mt-6 text-sm text-red-400">{msg}</p> : null;
  const s = a.subscription; const t = a.terms;
  const onTrial = s.status === "TRIAL_ACTIVE" && !s.internal_grant;
  const isActive = s.status === "ACTIVE";
  const row = "px-2 py-1";
  const toggle = (name: string) => setOpen(open === name ? null : name);

  return (
    <section className="mt-6 space-y-6 text-sm text-slate-300" data-testid="manual-billing">
      <div className="rounded border border-slate-800 p-4">
        <h2 className="font-medium text-white">Agreement and money</h2>
        {t ? (
          <p className="mt-1" data-testid="terms-summary">
            {t.package_code} · {t.billing_interval === "MONTHLY" ? "monthly" : "yearly"} · {t.units} trucks, {t.seats} office seats · price {formatCents(t.base_cents)}
            {t.price_source === "CUSTOM" ? " (custom)" : " (price list)"}
            {t.discount_total_cents ? ` · discount ${formatCents(t.discount_total_cents)}` : ""}{t.tax_cents ? ` · tax ${formatCents(t.tax_cents)}` : ""}
            {" "}· <strong className="text-white">{formatCents(t.total_cents)} per {t.billing_interval === "MONTHLY" ? "month" : "year"}</strong>
          </p>
        ) : <p className="mt-1 text-slate-400">No agreed price yet. Set the package and price first, then activate.</p>}
        <p className="mt-1 text-slate-400">
          Balance due <strong className="text-white">{formatCents(a.balance_due_cents)}</strong> · credit {formatCents(a.credit_cents)}
          {s.access_through ? ` · full access through ${s.access_through} (plus ${a.grace_days} days grace)` : ""}
        </p>
        {s.internal_grant ? <p className="mt-2 text-amber-300">This company has an internal non-billable grant. Revoke it below before billing the company.</p> : null}
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" className={btn} onClick={() => toggle("terms")}>{t ? "Change price, package or discount" : "Set price and package"}</button>
          {onTrial ? <button type="button" className={btn} disabled={!t} title={t ? "" : "Set the price first"} onClick={() => toggle("activate")}>Activate subscription</button> : null}
          {onTrial ? <button type="button" className={btn} onClick={() => toggle("extend")}>Extend trial</button> : null}
          {isActive ? <button type="button" className={btn} onClick={() => toggle("invoice")}>Issue next invoice</button> : null}
          {isActive || a.invoices.length > 0 ? <button type="button" className={btn} onClick={() => toggle("payment")}>Record payment</button> : null}
        </div>

        {open === "terms" && (
          <div className="mt-3 space-y-2 rounded border border-slate-800 p-3" data-testid="terms-form">
            <div className="flex flex-wrap gap-3">
              <label>Package <select className={`ml-1 ${input}`} value={pkg} onChange={(e) => setPkg(e.target.value)} aria-label="Package">
                {["BASIC", "PRO", "ENTERPRISE"].map((p) => <option key={p}>{p}</option>)}</select></label>
              <label>Billed <select className={`ml-1 ${input}`} value={interval} onChange={(e) => setInterval_(e.target.value)} aria-label="Interval">
                <option value="MONTHLY">monthly</option><option value="ANNUAL">yearly</option></select></label>
              <label>Trucks <input className={`ml-1 w-16 ${input}`} value={units} onChange={(e) => setUnits(e.target.value)} aria-label="Trucks" /></label>
              <label>Office seats <input className={`ml-1 w-16 ${input}`} value={seats} onChange={(e) => setSeats(e.target.value)} aria-label="Office seats" /></label>
            </div>
            <div className="flex flex-wrap gap-3">
              <label>Custom price per period $ <input className={`ml-1 w-28 ${input}`} value={custom} onChange={(e) => setCustom(e.target.value)} placeholder="blank = price list" aria-label="Custom price" /></label>
              <label>Discount % <input className={`ml-1 w-16 ${input}`} value={discPct} onChange={(e) => setDiscPct(e.target.value)} aria-label="Discount percent" /></label>
              <label>Discount $ <input className={`ml-1 w-20 ${input}`} value={discAmt} onChange={(e) => setDiscAmt(e.target.value)} aria-label="Discount amount" /></label>
              <label>Tax % <input className={`ml-1 w-16 ${input}`} value={tax} onChange={(e) => setTax(e.target.value)} aria-label="Tax percent" /></label>
            </div>
            <input className={`w-full ${input}`} placeholder="Note on the agreement (optional)" value={note} onChange={(e) => setNote(e.target.value)} aria-label="Agreement note" />
            <input className={`w-full ${input}`} placeholder="Reason for this price or change (required)" value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Terms reason" />
            {quote ? <p data-testid="quote" className="text-slate-300">Price {formatCents(quote.base_cents)} − discount {formatCents(quote.discount_cents)} + tax {formatCents(quote.tax_cents)} = <strong className="text-white">{formatCents(quote.total_cents)}</strong> ({quote.price_source === "CUSTOM" ? "custom price" : "from the price list"})</p> : null}
            <div className="flex gap-2">
              <button type="button" className={btn} disabled={busy} onClick={() => void showQuote()}>Show price</button>
              <button type="button" className={btn} disabled={busy || reason.trim().length < 5}
                onClick={() => void run(() => post(`/tenants/${tenantId}/terms`, termsBody()), "Saved.", () => { setOpen(null); setQuote(null); setReason(""); })}>Save agreement</button>
            </div>
          </div>
        )}
        {open === "activate" && (
          <div className="mt-3 space-y-2 rounded border border-slate-800 p-3">
            <p className="text-slate-400">Turns the trial into a paid subscription and issues the first invoice. Full access is guaranteed until the invoice is due.</p>
            <label>Payment due in <input className={`mx-1 w-14 ${input}`} value={dueDays} onChange={(e) => setDueDays(e.target.value)} aria-label="Due days" /> days</label>
            <input className={`w-full ${input}`} placeholder="Reason (required)" value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Activate reason" />
            <button type="button" className={btn} disabled={busy || why.trim().length < 5}
              onClick={() => void run(() => post(`/tenants/${tenantId}/activate`, { reason: why, due_days: parseInt(dueDays || "7", 10) }), "Subscription activated; first invoice issued.", () => { setOpen(null); setWhy(""); })}>Activate and issue first invoice</button>
          </div>
        )}
        {open === "extend" && (
          <div className="mt-3 space-y-2 rounded border border-slate-800 p-3">
            <label>Extend the trial by <input className={`mx-1 w-14 ${input}`} value={days} onChange={(e) => setDays(e.target.value)} aria-label="Extend days" /> days
              <span className="text-slate-500"> (counted from the current end, or from today if it already ended)</span></label>
            <input className={`w-full ${input}`} placeholder="Reason (required)" value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Extend reason" />
            <button type="button" className={btn} disabled={busy || why.trim().length < 5}
              onClick={() => void run(() => post(`/tenants/${tenantId}/extend-trial`, { days: parseInt(days || "0", 10), reason: why }), "Trial extended.", () => { setOpen(null); setWhy(""); })}>Extend trial</button>
          </div>
        )}
        {open === "invoice" && (
          <div className="mt-3 space-y-2 rounded border border-slate-800 p-3">
            <p className="text-slate-400">Issues the invoice for the next period using the agreement above. Any credit on the account pays it automatically.</p>
            <label>Payment due in <input className={`mx-1 w-14 ${input}`} value={dueDays} onChange={(e) => setDueDays(e.target.value)} aria-label="Invoice due days" /> days</label>
            <button type="button" className={btn} disabled={busy}
              onClick={() => void run(() => post(`/tenants/${tenantId}/invoices`, { due_days: parseInt(dueDays || "7", 10) }), "Invoice issued.", () => setOpen(null))}>Issue invoice</button>
          </div>
        )}
        {open === "payment" && (
          <div className="mt-3 space-y-2 rounded border border-slate-800 p-3" data-testid="payment-form">
            <p className="text-slate-400">Record money you actually received, only after it cleared your bank or you counted it. A screenshot from the customer is not enough.</p>
            <div className="flex flex-wrap gap-3">
              <label>How <select className={`ml-1 ${input}`} value={method} onChange={(e) => setMethod(e.target.value)} aria-label="Method">
                {PAYMENT_METHODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
              <label>Amount received $ <input className={`ml-1 w-28 ${input}`} value={amount} onChange={(e) => setAmount(e.target.value)} aria-label="Amount received" /></label>
              <label>Received on <input type="date" className={`ml-1 ${input}`} value={recv} onChange={(e) => setRecv(e.target.value)} aria-label="Received on" /></label>
            </div>
            <div className="flex flex-wrap gap-3">
              <label>Payer as shown <input className={`ml-1 w-56 ${input}`} value={payer} onChange={(e) => setPayer(e.target.value)} aria-label="Payer" /></label>
              <label>Reference <input className={`ml-1 w-44 ${input}`} value={ref} onChange={(e) => setRef(e.target.value)} aria-label="Reference" /></label>
            </div>
            <input className={`w-full ${input}`} placeholder="Internal note (optional)" value={pnote} onChange={(e) => setPnote(e.target.value)} aria-label="Payment note" />
            <button type="button" className={btn} disabled={busy || !amount.trim()}
              onClick={() => void run(async () => {
                const r = await platformAdminJson<{ allocated_cents: number; credit_cents: number; duplicate_reference?: boolean }>(`/platform/billing/tenants/${tenantId}/payments`, {
                  method: "POST", body: JSON.stringify({ method, amount_cents: dollarsToCents(amount), received_on: recv, payer: payer || null, reference: ref || null, note: pnote || null, idempotency_key: key }) });
                setMsg(`Payment recorded: ${formatCents(r.allocated_cents)} applied to invoices${r.credit_cents ? `, ${formatCents(r.credit_cents)} credit left` : ""}.${r.duplicate_reference ? " Note: this reference was used before." : ""}`);
              }, "", () => { setOpen(null); setAmount(""); setPayer(""); setRef(""); setPnote(""); setKey(newKey()); })}>Record payment</button>
          </div>
        )}
        {msg && <p className="mt-2 text-amber-300" role="status">{msg}</p>}
      </div>

      <div className="rounded border border-slate-800 p-4">
        <h2 className="font-medium text-white">Invoices</h2>
        {a.invoices.length === 0 ? <p className="mt-1 text-slate-400">No invoices yet.</p> : (
          <table className="mt-2 w-full text-left"><thead className="text-slate-400"><tr><th className={row}>Invoice</th><th className={row}>Period</th><th className={row}>Total</th><th className={row}>Paid</th><th className={row}>Due</th><th className={row}>Status</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-800">{a.invoices.map((i) => (
              <tr key={i.id}>
                <td className={row}><Link className="text-sky-400 hover:underline" to={PLATFORM.BILLING_INVOICE(i.id)}>{i.invoice_no}</Link></td>
                <td className={row}>{i.period_start} to {i.period_end}</td><td className={row}>{formatCents(i.total_cents)}</td><td className={row}>{formatCents(i.paid_cents)}</td>
                <td className={row}>{i.status === "ISSUED" ? `${formatCents(i.due_cents)} by ${i.due_on}` : "—"}</td>
                <td className={row}>{i.status === "ISSUED" ? "open" : i.status.toLowerCase()}</td>
                <td className={row}>{i.status === "ISSUED" && i.paid_cents === 0 ? (
                  <button type="button" className="text-red-400 hover:underline" disabled={busy} onClick={() => {
                    const r = window.prompt(`Void ${i.invoice_no}? Give a reason (at least 5 characters):`);
                    if (r && r.trim().length >= 5) void run(() => post(`/invoices/${i.id}/void`, { reason: r }), "Invoice voided.");
                  }}>Void</button>) : null}</td>
              </tr>))}</tbody></table>)}
      </div>

      <div className="rounded border border-slate-800 p-4">
        <h2 className="font-medium text-white">Payments</h2>
        {a.payments.length === 0 ? <p className="mt-1 text-slate-400">No payments recorded.</p> : (
          <table className="mt-2 w-full text-left"><thead className="text-slate-400"><tr><th className={row}>Received</th><th className={row}>Method</th><th className={row}>Amount</th><th className={row}>Payer / reference</th><th className={row}>By</th><th /></tr></thead>
            <tbody className="divide-y divide-slate-800">{a.payments.map((p) => (
              <tr key={p.id} className={p.kind === "REVERSAL" ? "text-slate-500" : ""}>
                <td className={row}>{p.received_on}</td><td className={row}>{p.kind === "REVERSAL" ? "REVERSAL" : p.method.toLowerCase()}</td>
                <td className={row}>{p.kind === "REVERSAL" ? "−" : ""}{formatCents(p.amount_cents)}</td>
                <td className={row}>{[p.payer, p.reference].filter(Boolean).join(" · ") || (p.reverse_reason ? `reason: ${p.reverse_reason}` : "—")}</td><td className={row}>{p.recorded_by}</td>
                <td className={row}>{p.kind === "PAYMENT" && !p.reversed_by_id ? (
                  <button type="button" className="text-red-400 hover:underline" disabled={busy} onClick={() => {
                    const r = window.prompt("Reverse this payment (bounced cheque, wrong company, entered by mistake)? Give a reason:");
                    if (r && r.trim().length >= 5) void run(() => post(`/payments/${p.id}/reverse`, { reason: r }), "Payment reversed.");
                  }}>Reverse</button>) : p.reversed_by_id ? "reversed" : null}</td>
              </tr>))}</tbody></table>)}
      </div>
    </section>
  );
}
