import { useEffect, useState } from "react";
import { platformAdminJson } from "../../lib/platformAdminFetch";
import { dollarsToCents, formatCents, type ManualAccount } from "../../types/platformBilling";
import { ghostBtn, inputCls, primaryBtn } from "./Ui";

type Run = (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>;
type Quote = { base_cents: number; discount_cents: number; net_cents: number; tax_cents: number; total_cents: number; price_source: string };
const post = (path: string, body: unknown) => platformAdminJson(`/platform/billing${path}`, { method: "POST", body: JSON.stringify(body) });
const box = "mt-4 space-y-2 rounded-lg border border-slate-700 bg-slate-900/50 p-4 text-sm";

export function TermsForm({ a, tenantId, busy, run, close }: { a: ManualAccount; tenantId: number; busy: boolean; run: Run; close: () => void }) {
  const t = a.terms;
  const [pkg, setPkg] = useState(t?.package_code ?? a.subscription.package_code ?? "BASIC");
  const [interval, setInterval_] = useState(t?.billing_interval ?? "MONTHLY");
  const [units, setUnits] = useState(String(t?.units ?? 3)); const [seats, setSeats] = useState(String(t?.seats ?? 2));
  const [custom, setCustom] = useState(t?.price_source === "CUSTOM" ? (t.base_cents / 100).toFixed(2) : "");
  const [discPct, setDiscPct] = useState(String((t?.discount_bps ?? 0) / 100)); const [discAmt, setDiscAmt] = useState(t?.discount_cents ? (t.discount_cents / 100).toFixed(2) : "");
  const [tax, setTax] = useState(String((t?.tax_rate_bps ?? 0) / 100)); const [taxLabel, setTaxLabel] = useState(t?.tax_label ?? "");
  const [note, setNote] = useState(t?.note ?? ""); const [reason, setReason] = useState(""); const [quote, setQuote] = useState<Quote | null>(null);
  const body = () => ({ package_code: pkg, billing_interval: interval, units: parseInt(units || "0", 10), seats: parseInt(seats || "0", 10), custom_price_cents: dollarsToCents(custom),
    discount_percent: parseFloat(discPct || "0"), discount_cents: dollarsToCents(discAmt) ?? 0, tax_rate_percent: parseFloat(tax || "0"), tax_label: taxLabel || null, note: note || null, reason });
  return (
    <div className={box} data-testid="terms-form">
      <div className="flex flex-wrap gap-3">
        <label>Package <select className={`ml-1 ${inputCls}`} value={pkg} onChange={(e) => setPkg(e.target.value)} aria-label="Package">{["BASIC", "PRO", "ENTERPRISE"].map((p) => <option key={p}>{p}</option>)}</select></label>
        <label>Billed <select className={`ml-1 ${inputCls}`} value={interval} onChange={(e) => setInterval_(e.target.value as "MONTHLY" | "ANNUAL")} aria-label="Interval"><option value="MONTHLY">monthly</option><option value="ANNUAL">yearly</option></select></label>
        <label>Trucks <input className={`ml-1 w-16 ${inputCls}`} value={units} onChange={(e) => setUnits(e.target.value)} aria-label="Trucks" /></label>
        <label>Office seats <input className={`ml-1 w-16 ${inputCls}`} value={seats} onChange={(e) => setSeats(e.target.value)} aria-label="Office seats" /></label>
      </div>
      <div className="flex flex-wrap gap-3">
        <label>Custom price per period $ <input className={`ml-1 w-28 ${inputCls}`} value={custom} onChange={(e) => setCustom(e.target.value)} placeholder="blank = price list" aria-label="Custom price" /></label>
        <label>Discount % <input className={`ml-1 w-16 ${inputCls}`} value={discPct} onChange={(e) => setDiscPct(e.target.value)} aria-label="Discount percent" /></label>
        <label>Discount $ <input className={`ml-1 w-20 ${inputCls}`} value={discAmt} onChange={(e) => setDiscAmt(e.target.value)} aria-label="Discount amount" /></label>
        <label>Tax % <input className={`ml-1 w-16 ${inputCls}`} value={tax} onChange={(e) => setTax(e.target.value)} aria-label="Tax percent" /></label>
        <label>Tax name <input className={`ml-1 w-36 ${inputCls}`} value={taxLabel} onChange={(e) => setTaxLabel(e.target.value)} placeholder="HST 13% (ON)" aria-label="Tax name" /></label>
      </div>
      <input className={`w-full ${inputCls}`} placeholder="Note on the agreement (optional)" value={note} onChange={(e) => setNote(e.target.value)} aria-label="Agreement note" />
      <input className={`w-full ${inputCls}`} placeholder="Reason for this price or change (required)" value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Terms reason" />
      {quote ? <p data-testid="quote" className="text-slate-300">Price {formatCents(quote.base_cents)} − discount {formatCents(quote.discount_cents)} + tax {formatCents(quote.tax_cents)} = <strong className="text-white">{formatCents(quote.total_cents)}</strong> ({quote.price_source === "CUSTOM" ? "custom price" : "from the price list"})</p> : null}
      <p className="text-xs text-slate-500">A change applies to the next invoice. Invoices already issued keep their amounts.</p>
      <div className="flex gap-2">
        <button type="button" className={ghostBtn} disabled={busy} onClick={() => void run(async () => { setQuote(await platformAdminJson<Quote>(`/platform/billing/tenants/${tenantId}/quote`, { method: "POST", body: JSON.stringify(body()) })); }, "Price calculated (not saved).")}>Show price</button>
        <button type="button" className={primaryBtn} disabled={busy || reason.trim().length < 5} onClick={() => void run(() => post(`/tenants/${tenantId}/terms`, body()), "Agreement saved.", close)}>Save agreement</button>
        <button type="button" className={ghostBtn} onClick={close}>Close</button>
      </div>
    </div>
  );
}

export function ActivateForm({ tenantId, busy, run, close }: { tenantId: number; busy: boolean; run: Run; close: () => void }) {
  const [dueDays, setDueDays] = useState("7"); const [why, setWhy] = useState("");
  return (
    <div className={box}>
      <p className="text-slate-400">Turns the trial into a paid subscription and issues the first invoice. Full access is guaranteed until the invoice is due.</p>
      <label>Payment due in <input className={`mx-1 w-14 ${inputCls}`} value={dueDays} onChange={(e) => setDueDays(e.target.value)} aria-label="Due days" /> days</label>
      <input className={`w-full ${inputCls}`} placeholder="Reason (required)" value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Activate reason" />
      <div className="flex gap-2">
        <button type="button" className={primaryBtn} disabled={busy || why.trim().length < 5} onClick={() => void run(() => post(`/tenants/${tenantId}/activate`, { reason: why, due_days: parseInt(dueDays || "7", 10) }), "Subscription activated; first invoice issued.", close)}>Activate and issue first invoice</button>
        <button type="button" className={ghostBtn} onClick={close}>Close</button>
      </div>
    </div>
  );
}

export function ExtendForm({ tenantId, busy, run, close }: { tenantId: number; busy: boolean; run: Run; close: () => void }) {
  const [days, setDays] = useState("14"); const [why, setWhy] = useState("");
  return (
    <div className={box}>
      <label>Extend the trial by <input className={`mx-1 w-14 ${inputCls}`} value={days} onChange={(e) => setDays(e.target.value)} aria-label="Extend days" /> days
        <span className="text-slate-500"> (from the current end, or from today if it already ended; up to 90)</span></label>
      <input className={`w-full ${inputCls}`} placeholder="Reason (required)" value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Extend reason" />
      <div className="flex gap-2">
        <button type="button" className={primaryBtn} disabled={busy || why.trim().length < 5} onClick={() => void run(() => post(`/tenants/${tenantId}/extend-trial`, { days: parseInt(days || "0", 10), reason: why }), "Trial extended.", close)}>Extend trial</button>
        <button type="button" className={ghostBtn} onClick={close}>Close</button>
      </div>
    </div>
  );
}

export function InvoiceForm({ tenantId, busy, run, close }: { tenantId: number; busy: boolean; run: Run; close: () => void }) {
  const [dueDays, setDueDays] = useState("7");
  return (
    <div className={box}>
      <p className="text-slate-400">Issues the invoice for the next period using the agreement. Any credit on the account pays it automatically.</p>
      <label>Payment due in <input className={`mx-1 w-14 ${inputCls}`} value={dueDays} onChange={(e) => setDueDays(e.target.value)} aria-label="Invoice due days" /> days</label>
      <div className="flex gap-2">
        <button type="button" className={primaryBtn} disabled={busy} onClick={() => void run(() => post(`/tenants/${tenantId}/invoices`, { due_days: parseInt(dueDays || "7", 10) }), "Invoice issued.", close)}>Issue invoice</button>
        <button type="button" className={ghostBtn} onClick={close}>Close</button>
      </div>
    </div>
  );
}

export function CreditNoteForm({ a, busy, run, close }: { a: ManualAccount; busy: boolean; run: Run; close: () => void }) {
  const open = a.invoices.filter((i) => i.status === "ISSUED" && i.due_cents > 0);
  const [inv, setInv] = useState(open[0]?.id ?? 0); const [amt, setAmt] = useState(""); const [why, setWhy] = useState("");
  useEffect(() => { if (!inv && open[0]) setInv(open[0].id); }, [inv, open]);
  if (!open.length) return <div className={box}><p className="text-slate-400">There is no open invoice to credit. To undo a payment, reverse it in the Payments list.</p><button type="button" className={ghostBtn} onClick={close}>Close</button></div>;
  const sel = open.find((i) => i.id === inv) ?? open[0];
  return (
    <div className={box}>
      <p className="text-slate-400">A credit note lowers one open invoice (a service concession or a waived charge). It is permanent and shows on the invoice. Use Reverse on a payment for money that came back.</p>
      <div className="flex flex-wrap gap-3">
        <label>Invoice <select className={`ml-1 ${inputCls}`} value={sel.id} onChange={(e) => setInv(parseInt(e.target.value, 10))} aria-label="Credit invoice">
          {open.map((i) => <option key={i.id} value={i.id}>{i.invoice_no} · {formatCents(i.due_cents)} due</option>)}</select></label>
        <label>Credit $ <input className={`ml-1 w-28 ${inputCls}`} value={amt} onChange={(e) => setAmt(e.target.value)} placeholder={(sel.due_cents / 100).toFixed(2)} aria-label="Credit amount" /></label>
      </div>
      <input className={`w-full ${inputCls}`} placeholder="Reason (required)" value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Credit reason" />
      <div className="flex gap-2">
        <button type="button" className={primaryBtn} disabled={busy || why.trim().length < 5 || !amt.trim()}
          onClick={() => void run(() => post(`/invoices/${sel.id}/credit-note`, { amount_cents: dollarsToCents(amt), reason: why }), "Credit note issued.", close)}>Issue credit note</button>
        <button type="button" className={ghostBtn} onClick={close}>Close</button>
      </div>
    </div>
  );
}

export function CancelForm({ a, tenantId, busy, run, close }: { a: ManualAccount; tenantId: number; busy: boolean; run: Run; close: () => void }) {
  const through = a.subscription.access_through ?? new Date().toISOString().slice(0, 10);
  const [on, setOn] = useState(a.cancel_at ?? through); const [why, setWhy] = useState("");
  return (
    <div className={box}>
      <p className="text-slate-400">The company keeps full access until this date, no more invoices are issued for periods after it, then the subscription is closed by the daily job. Data is kept.</p>
      <label>Access ends on <input type="date" className={`ml-1 ${inputCls}`} value={on} onChange={(e) => setOn(e.target.value)} aria-label="Cancel on" /></label>
      <input className={`w-full ${inputCls}`} placeholder="Reason (required)" value={why} onChange={(e) => setWhy(e.target.value)} aria-label="Cancel reason" />
      <div className="flex gap-2">
        <button type="button" className={primaryBtn} disabled={busy || why.trim().length < 5} onClick={() => void run(() => post(`/tenants/${tenantId}/cancel`, { cancel_on: on, reason: why }), "Cancellation scheduled.", close)}>Schedule cancellation</button>
        <button type="button" className={ghostBtn} onClick={close}>Close</button>
      </div>
    </div>
  );
}
