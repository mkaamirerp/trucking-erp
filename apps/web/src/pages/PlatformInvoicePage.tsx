import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import { formatCents, type InvoiceRow, type Seller } from "../types/platformBilling";

type Doc = { invoice: InvoiceRow; company: { name: string; slug: string; account_no: string }; seller: Seller };

/** A printable invoice (browser Print → Save as PDF). Seller details come from Billing → Seller and payment details. */
export default function PlatformInvoicePage() {
  const { invoiceId } = useParams<{ invoiceId: string }>();
  const [d, setD] = useState<Doc | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    platformAdminJson<Doc>(`/platform/billing/invoices/${invoiceId}`).then(setD).catch((e) => {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setErr(e instanceof Error ? e.message : "Could not load the invoice");
    });
  }, [invoiceId]);
  if (err) return <p className="text-sm text-red-400">{err}</p>;
  if (!d) return <p className="text-sm text-slate-400">Loading…</p>;
  const i = d.invoice; const s = d.seller;
  return (
    <div data-testid="invoice-page">
      <div className="print:hidden mb-3 flex items-center gap-4 text-sm">
        <Link to={PLATFORM.BILLING_ACCOUNT(parseInt(d.company.account_no.slice(1), 10))} className="text-sky-400 hover:underline">← Account {d.company.account_no}</Link>
        <a className="rounded bg-sky-700 px-3 py-1 text-white" href={`/api/v1/platform/billing/invoices/${i.id}/pdf`} target="_blank" rel="noreferrer">Download PDF</a>
        <button type="button" className="rounded border border-slate-600 px-3 py-1 text-slate-200" onClick={() => window.print()}>Print</button>
        {!s.legal_name ? <Link to={PLATFORM.BILLING_SELLER} className="text-amber-300 hover:underline">Seller details are empty: set them first</Link> : null}
      </div>
      <article className="max-w-3xl rounded bg-white p-8 text-slate-900 print:rounded-none print:p-0">
        <div className="flex justify-between">
          <div><h1 className="text-2xl font-semibold">Invoice</h1><p className="text-sm">{i.invoice_no}{i.status === "VOID" ? " · VOID" : i.status === "PAID" ? " · PAID" : ""}</p></div>
          <div className="text-right text-sm"><p className="font-semibold">{s.legal_name || "TruckERP"}</p><p className="whitespace-pre-line">{s.address}</p>{s.tax_number ? <p>Tax no. {s.tax_number}</p> : null}</div>
        </div>
        <div className="mt-6 flex justify-between text-sm">
          <div><p className="text-slate-500">Bill to</p><p className="font-semibold">{d.company.name}</p><p>Account {d.company.account_no}</p></div>
          <div className="text-right"><p>Issued {i.issued_at.slice(0, 10)}</p><p>Period {i.period_start} to {i.period_end}</p><p>Due {i.due_on}</p></div>
        </div>
        <table className="mt-6 w-full text-left text-sm"><thead className="border-b border-slate-300 text-slate-500"><tr><th className="py-1">Description</th><th className="py-1 text-right">Amount ({i.currency})</th></tr></thead>
          <tbody>{i.lines.map((l, n) => (<tr key={n} className="border-b border-slate-100"><td className="py-1">{l.description}{l.detail ? <span className="block text-xs text-slate-500">{l.detail}</span> : null}</td><td className="py-1 text-right">{formatCents(l.amount_cents)}</td></tr>))}</tbody></table>
        <div className="mt-3 ml-auto w-64 text-sm">
          {i.tax_cents || i.tax_label ? <div className="flex justify-between"><span>{i.tax_label || "Tax"}</span><span>{formatCents(i.tax_cents)}</span></div> : null}
          <div className="flex justify-between font-semibold"><span>Total</span><span>{formatCents(i.total_cents)}</span></div>
          <div className="flex justify-between"><span>Paid</span><span>{formatCents(i.paid_cents)}</span></div>
          {i.credited_cents ? <div className="flex justify-between"><span>Credit notes</span><span>{formatCents(i.credited_cents)}</span></div> : null}
          <div className="flex justify-between font-semibold"><span>Amount due</span><span>{formatCents(i.due_cents)}</span></div>
        </div>
        {s.payment_instructions ? <div className="mt-6 text-sm"><p className="font-semibold">How to pay</p><p className="whitespace-pre-line">{s.payment_instructions}</p><p>Please quote {i.invoice_no} or {d.company.account_no}.</p></div> : null}
        {s.invoice_footer ? <p className="mt-6 whitespace-pre-line text-xs text-slate-500">{s.invoice_footer}</p> : null}
        {i.status === "VOID" ? <p className="mt-4 text-sm text-red-700">Voided {i.voided_at?.slice(0, 10)}: {i.void_reason}</p> : null}
      </article>
    </div>
  );
}
