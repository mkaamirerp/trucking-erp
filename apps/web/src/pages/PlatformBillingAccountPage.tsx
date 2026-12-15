import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import PlatformTenantBillingPanel from "../components/PlatformTenantBillingPanel";
import { ActivateForm, CancelForm, CreditNoteForm, ExtendForm, InvoiceForm, TermsForm } from "../components/billing/AccountForms";
import { Badge, Card, ghostBtn, primaryBtn, Row, SectionTitle } from "../components/billing/Ui";
import { formatCents, type InvoiceRow, type ManualAccount } from "../types/platformBilling";
import { addDays, daysBetween, fmtDate, methodLabel, stateInfo, title } from "../lib/billingFormat";

type Tone = "amber" | "red" | "sky" | "green" | "slate" | "violet";
const BANNER: Record<Tone, string> = {
  amber: "border-amber-900/70 bg-amber-950/25 text-amber-200", red: "border-red-900/70 bg-red-950/30 text-red-200", sky: "border-sky-900/70 bg-sky-950/30 text-sky-200",
  green: "border-emerald-900/70 bg-emerald-950/25 text-emerald-200", slate: "border-slate-700 bg-slate-900/60 text-slate-200", violet: "border-violet-900/70 bg-violet-950/30 text-violet-200",
};
const ACTION_LABEL: Record<string, string> = {
  "terms.set": "Price, package or discount saved", "subscription.activated": "Subscription activated", "invoice.issued": "Invoice issued", "invoice.voided": "Invoice voided",
  "invoice.emailed": "Invoice emailed", "payment.recorded": "Payment recorded", "payment.reversed": "Payment reversed", "trial.extended": "Trial extended",
  "credit_note.issued": "Credit note issued", "cancel.scheduled": "Cancellation scheduled", "cancel.withdrawn": "Cancellation withdrawn", "subscription.cancelled": "Subscription closed",
  "grant.created": "Internal grant added", "grant.revoked": "Internal grant revoked",
};
function historyLine(h: ManualAccount["history"][number]): string {
  const d = h.detail ?? {};
  const bits: string[] = [];
  if (typeof d.no === "string") bits.push(d.no);
  if (typeof d.invoice === "string") bits.push(`on ${d.invoice}`);
  if (typeof d.amount_cents === "number") bits.push(formatCents(d.amount_cents));
  if (typeof d.days === "number") bits.push(`${d.days} days`);
  if (typeof d.cancel_on === "string") bits.push(`ends ${fmtDate(d.cancel_on)}`);
  if (typeof d.package === "string") bits.push(d.package);
  if (typeof d.reason === "string" && d.reason) bits.push(`“${d.reason}”`);
  return `${ACTION_LABEL[h.action] ?? h.action}${bits.length ? ` · ${bits.join(" · ")}` : ""} · ${h.actor}`;
}

export default function PlatformBillingAccountPage() {
  const { tenantId: idParam } = useParams<{ tenantId: string }>();
  const tenantId = idParam ? parseInt(idParam, 10) : NaN;
  const [a, setA] = useState<ManualAccount | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setA(await platformAdminJson<ManualAccount>(`/platform/billing/tenants/${tenantId}/account`)); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Failed to load");
    }
  }, [tenantId]);
  useEffect(() => { if (Number.isFinite(tenantId)) void load(); }, [load, tenantId]);

  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => {
    setBusy(true); setMsg(null);
    try { await fn(); if (ok) setMsg(ok); after?.(); await load(); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setMsg(e instanceof Error ? e.message : "Request failed");
    } finally { setBusy(false); }
  };
  const post = (path: string, body?: unknown) => platformAdminJson(`/platform/billing${path}`, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

  if (!Number.isFinite(tenantId)) return <p className="text-sm text-red-400">Invalid account.</p>;
  if (!a) return msg ? <p className="text-sm text-red-400">{msg}</p> : <p className="text-sm text-slate-400">Loading…</p>;

  const s = a.subscription; const t = a.terms; const today = new Date().toISOString().slice(0, 10);
  const info = stateInfo({ state: s.billing_state, grace_ends_at: s.grace_ends_at ?? null, trial_ends_at: s.trial_ends_at, review_by: s.internal_grant?.review_by ?? null, cancel_at: a.cancel_at, sub_status: s.status });
  const openInv = a.invoices.filter((i) => i.status === "ISSUED" && i.due_cents > 0);
  const oldestOpen = [...openInv].sort((x, y) => x.period_start.localeCompare(y.period_start))[0];
  const lastInv = a.invoices.find((i) => i.status !== "VOID");
  const lastPay = a.payments.find((p) => p.kind === "PAYMENT" && !p.reversed_by_id);
  const onTrial = s.status === "TRIAL_ACTIVE" && !s.internal_grant;
  const isActive = s.status === "ACTIVE";
  const per = t?.billing_interval === "ANNUAL" ? "year" : "month";
  const monthlyNet = t ? Math.round(t.net_cents / (t.billing_interval === "ANNUAL" ? 12 : 1)) : null;
  const periodNow = a.invoices.filter((i) => i.status === "PAID" && i.period_start <= today).sort((x, y) => y.period_start.localeCompare(x.period_start))[0] ?? lastInv;
  const toggle = (n: string) => setOpen(open === n ? null : n);
  const close = () => setOpen(null);

  let banner: { tone: Tone; head: string; text: string } | null = null;
  switch (s.billing_state) {
    case "past_due": {
      const day = s.access_through ? Math.max(1, daysBetween(s.access_through, today)) : 1;
      banner = { tone: "amber", head: `Past due · grace day ${Math.min(day, a.grace_days)} of ${a.grace_days}`, text: `${oldestOpen ? `${oldestOpen.invoice_no} (${formatCents(oldestOpen.due_cents)}) was due ${fmtDate(oldestOpen.due_on)}. ` : ""}Full access continues. If still unpaid after ${fmtDate(s.grace_ends_at)}, new work stops and the workspace becomes read-only.` };
      break; }
    case "payment_overdue":
      banner = { tone: "red", head: "Restricted · payment overdue", text: `The workspace has been read-only since ${fmtDate(s.grace_ends_at ? addDays(s.grace_ends_at, 1) : null)}; the owner can still sign in and see this status. Recording the payment restores full access immediately.` };
      break;
    case "trial":
      banner = { tone: "sky", head: `Trial · ${s.trial_days_left ?? 0} ${s.trial_days_left === 1 ? "day" : "days"} left`, text: `Ends ${fmtDate(s.trial_ends_at)}. ${t ? "A price is set: activate to start billing." : "No price is set yet: set the price and package, then activate."}` };
      break;
    case "trial_expired":
      banner = { tone: "amber", head: "Trial over · in the grace period", text: `Full access continues until ${fmtDate(s.grace_ends_at)}. After that the workspace becomes read-only until you activate a plan or extend the trial.` };
      break;
    case "trial_ended":
      banner = { tone: "red", head: "Restricted · trial ended", text: "The trial and its grace period are over, so the workspace is read-only. Activate a plan, or extend the trial, to restore full access immediately." };
      break;
    case "paid":
      banner = a.cancel_at ? { tone: "slate", head: `Cancelling · access ends ${fmtDate(a.cancel_at)}`, text: "The company keeps what it paid for. No further invoices are issued after that date." }
        : { tone: "green", head: `Active · paid through ${fmtDate(s.access_through)}`, text: "Full access. Nothing is due." };
      break;
    case "internal":
      banner = { tone: "violet", head: "Internal non-billable company", text: `Never charged and no trial clock. Review by ${fmtDate(s.internal_grant?.review_by)}.` };
      break;
    default:
      banner = s.status === "CANCELLED" ? { tone: "slate", head: "Cancelled", text: "The subscription is closed. The company's data is kept." } : null;
  }

  const sendInvoice = (i: InvoiceRow) => void run(async () => {
    const r = await post(`/invoices/${i.id}/send`) as { sent_to: string | null; result: string };
    setMsg(r.result === "sent" ? `Invoice ${i.invoice_no} emailed to ${r.sent_to}.` : `Email to ${r.sent_to} failed. It is kept in the email list below.`);
  }, "");
  const row = "px-2 py-2";

  return (
    <div data-testid="platform-billing-account" className="text-sm text-slate-300">
      <Link to={PLATFORM.BILLING} className="text-sky-400 hover:underline">← Billing</Link>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight text-white">Account {a.account_no}</h1>
      <p className="mt-1 text-slate-400">{a.name} · <span className="font-mono text-xs">{a.slug}</span> · <Link className="text-sky-400 hover:underline" to={PLATFORM.TENANT_DETAIL(a.tenant_id)}>Tenant {a.tenant_id} technical page</Link></p>

      {banner ? (
        <div className={`mt-4 rounded-lg border p-4 ${BANNER[banner.tone]}`} data-testid="banner">
          <p className="font-semibold">{banner.head}</p><p className="mt-1">{banner.text}</p>
        </div>
      ) : null}

      <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card title="Subscription">
          <p className="text-xl font-semibold text-white" data-testid="plan">{t ? `${title(t.package_code)} · ${t.billing_interval === "MONTHLY" ? "monthly" : "yearly"}` : s.internal_grant ? "Internal grant" : `Trial${s.package_code ? ` · wants ${title(s.package_code)}` : ""}`}</p>
          <div className="mt-2">
            <Row k="Status"><Badge tone={info.tone}>{info.label}</Badge></Row>
            {t ? <Row k="Price"><span data-testid="terms-summary">{formatCents(t.base_cents)} {t.price_source === "CUSTOM" ? "custom" : "price list"}{t.discount_total_cents ? ` − ${formatCents(t.discount_total_cents)}` : ""}</span></Row> : null}
            {periodNow ? <Row k="Period">{fmtDate(periodNow.period_start)} – {fmtDate(addDays(periodNow.period_end, -1))}</Row> : null}
            <Row k="Paid through">{fmtDate(s.access_through)}</Row>
            <Row k="Customer since">{fmtDate(a.customer_since)}{a.activated_at ? "" : " (trial)"}</Row>
          </div>
        </Card>
        <Card title="Purchased capacity">
          {t ? (<div>
            <Row k="Trucks">{t.units}</Row><Row k="Office seats">{t.seats}</Row>
            <Row k="Per month before tax">{formatCents(monthlyNet)}</Row>
            <Row k={`Per ${per} with tax`}><strong className="text-white">{formatCents(t.total_cents)}</strong></Row>
          </div>) : <p className="text-slate-400">No agreed capacity yet. Set the package and price first.</p>}
          <p className="mt-2 text-xs text-slate-500">Live use is shown only inside the company's workspace.</p>
        </Card>
        <Card title="Money">
          <Row k="Balance due"><span className={a.balance_due_cents ? "font-semibold text-amber-300" : ""}>{formatCents(a.balance_due_cents)}</span></Row>
          <Row k="Credit on account">{formatCents(a.credit_cents)}</Row>
          <Row k="Last payment">{lastPay ? `${formatCents(lastPay.amount_cents)} · ${methodLabel(lastPay.method)}` : "None yet"}</Row>
          <Row k="Last payment date">{lastPay ? fmtDate(lastPay.received_on) : "—"}</Row>
          <Row k="Next invoice">{isActive && lastInv && !openInv.length ? fmtDate(lastInv.period_end) : "—"}</Row>
        </Card>
        <Card title="Billing contact">
          {a.contact ? (<div>
            <Row k="Authority">Company owner</Row><Row k="Name">{a.contact.name}</Row>
            <Row k="Receipts to"><span className="break-all">{a.contact.email}</span>{a.contact.email_verified ? " · verified" : " · not verified"}</Row>
            <Row k="Phone">{a.contact.phone}</Row><Row k="Bill-to">{a.contact.address ?? "No address on file"}</Row>
            <Row k="Tax">{t ? (t.tax_label || (t.tax_rate_bps ? `${t.tax_rate_bps / 100}%` : "None")) : "—"}</Row>
          </div>) : <p className="text-amber-300">No owner contact on file. Emails cannot be sent.</p>}
        </Card>
      </div>

      <div className="mt-4 flex flex-wrap gap-2" data-testid="actions">
        <Link className={primaryBtn} to={PLATFORM.BILLING_RECORD_PAYMENT_FOR(a.tenant_id)}>Record payment</Link>
        <button type="button" className={ghostBtn} disabled={busy || !lastInv} title={lastInv ? "" : "No invoice yet"} onClick={() => lastInv && sendInvoice(oldestOpen ?? lastInv)}>Resend invoice</button>
        <button type="button" className={ghostBtn} disabled={busy || openInv.length === 0} title={openInv.length ? "" : "No open invoice to credit"} onClick={() => toggle("credit")}>Credit note or adjustment</button>
        <button type="button" className={ghostBtn} onClick={() => toggle("terms")}>{t ? "Change price, package or discount" : "Set price and package"}</button>
        {onTrial ? <button type="button" className={ghostBtn} disabled={!t} title={t ? "" : "Set the price first"} onClick={() => toggle("activate")}>Activate subscription</button> : null}
        {onTrial || s.billing_state === "trial_ended" || s.billing_state === "trial_expired" ? <button type="button" className={ghostBtn} onClick={() => toggle("extend")}>Extend trial</button> : <button type="button" className={ghostBtn} disabled title="Only a company on a trial">Extend trial</button>}
        {isActive ? <button type="button" className={ghostBtn} onClick={() => toggle("invoice")}>Issue next invoice</button> : null}
        {isActive && !a.cancel_at ? <button type="button" className={ghostBtn} onClick={() => toggle("cancel")}>Cancel at period end</button> : null}
        {isActive && a.cancel_at ? <button type="button" className={ghostBtn} disabled={busy} onClick={() => void run(() => post(`/tenants/${tenantId}/cancel`, { cancel_on: null, reason: "Cancellation withdrawn" }), "Cancellation withdrawn.")}>Keep subscription</button> : null}
      </div>
      {open === "terms" && <TermsForm a={a} tenantId={tenantId} busy={busy} run={run} close={close} />}
      {open === "activate" && <ActivateForm tenantId={tenantId} busy={busy} run={run} close={close} />}
      {open === "extend" && <ExtendForm tenantId={tenantId} busy={busy} run={run} close={close} />}
      {open === "invoice" && <InvoiceForm tenantId={tenantId} busy={busy} run={run} close={close} />}
      {open === "credit" && <CreditNoteForm a={a} busy={busy} run={run} close={close} />}
      {open === "cancel" && <CancelForm a={a} tenantId={tenantId} busy={busy} run={run} close={close} />}
      {msg ? <p className="mt-3 text-amber-300" role="status">{msg}</p> : null}

      <SectionTitle>Invoices</SectionTitle>
      {a.invoices.length === 0 ? <p className="rounded-lg border border-slate-800 p-3 text-slate-400">No invoices yet.</p> : (
        <div className="overflow-x-auto rounded-lg border border-slate-800">
          <table className="min-w-full text-left" data-testid="invoices">
            <thead className="bg-slate-900/70 text-slate-400"><tr>{["Number", "Period", "Lines", "Total", "Paid · credit", "Due", "Status", ""].map((h, n) => <th key={n} className={`${row} font-normal ${["Total", "Paid · credit", "Due"].includes(h) ? "text-right" : ""}`}>{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-800">{a.invoices.map((i) => (
              <tr key={i.id} className={i.status === "VOID" ? "text-slate-500" : ""}>
                <td className={row}><Link className="text-sky-400 hover:underline" to={PLATFORM.BILLING_INVOICE(i.id)}>{i.invoice_no}</Link>
                  <a className="block text-xs text-slate-400 hover:underline" href={`/api/v1/platform/billing/invoices/${i.id}/pdf`} target="_blank" rel="noreferrer">View PDF</a></td>
                <td className={`${row} whitespace-nowrap`}>{fmtDate(i.period_start)} – {fmtDate(addDays(i.period_end, -1))}</td>
                <td className={row}>{i.lines.map((l) => `${l.description.replace(/^TruckERP /, "").split(",")[0]} ${formatCents(l.amount_cents)}`).join(" · ")}{i.tax_cents ? ` · ${i.tax_label || "Tax"} ${formatCents(i.tax_cents)}` : ""}</td>
                <td className={`${row} text-right`}>{formatCents(i.total_cents)}</td>
                <td className={`${row} text-right`}>{formatCents(i.paid_cents + i.credited_cents)}</td>
                <td className={`${row} text-right ${i.due_cents ? "text-amber-300" : ""}`}>{formatCents(i.due_cents)}</td>
                <td className={row}><Badge tone={i.status === "PAID" ? "green" : i.status === "VOID" ? "slate" : daysBetween(i.due_on, today) > 0 ? "red" : "amber"}>{i.status === "ISSUED" ? (daysBetween(i.due_on, today) > 0 ? "Overdue" : "Open") : title(i.status)}</Badge>
                  {i.status === "ISSUED" ? <span className="block text-xs text-slate-400">due {fmtDate(i.due_on)}</span> : null}</td>
                <td className={`${row} whitespace-nowrap text-right`}>
                  {i.status !== "VOID" ? <button type="button" className="mr-3 text-sky-400 hover:underline" disabled={busy} onClick={() => sendInvoice(i)}>Email</button> : null}
                  {i.status === "ISSUED" && i.paid_cents === 0 && i.credited_cents === 0 ? (
                    <button type="button" className="text-red-400 hover:underline" disabled={busy} onClick={() => {
                      const r = window.prompt(`Void ${i.invoice_no}? Give a reason (at least 5 characters):`);
                      if (r && r.trim().length >= 5) void run(() => post(`/invoices/${i.id}/void`, { reason: r }), "Invoice voided.");
                    }}>Void</button>) : null}
                </td>
              </tr>))}</tbody>
          </table>
        </div>)}

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-2">
        <div>
          <SectionTitle>Payments, reversals and credit notes</SectionTitle>
          {a.payments.length === 0 && a.credit_notes.length === 0 ? <p className="rounded-lg border border-slate-800 p-3 text-slate-400">Nothing recorded.</p> : (
            <table className="w-full overflow-hidden rounded-lg border border-slate-800 text-left" data-testid="payments">
              <thead className="bg-slate-900/70 text-slate-400"><tr><th className={`${row} font-normal`}>Date</th><th className={`${row} font-normal`}>Method</th><th className={`${row} text-right font-normal`}>Amount</th><th /></tr></thead>
              <tbody className="divide-y divide-slate-800">
                {a.payments.map((p) => (
                  <tr key={`p${p.id}`} className={p.kind === "REVERSAL" || p.reversed_by_id ? "text-slate-500" : ""}>
                    <td className={`${row} whitespace-nowrap`}>{fmtDate(p.received_on)}</td>
                    <td className={row}>{p.kind === "REVERSAL" ? "Reversal" : methodLabel(p.method)}<span className="block text-xs text-slate-500">{[p.payer, p.reference].filter(Boolean).join(" · ") || (p.reverse_reason ? `reason: ${p.reverse_reason}` : "")}</span></td>
                    <td className={`${row} text-right`}>{p.kind === "REVERSAL" ? "−" : ""}{formatCents(p.amount_cents)}</td>
                    <td className={`${row} text-right`}>{p.kind === "PAYMENT" && !p.reversed_by_id ? (
                      <button type="button" className="text-red-400 hover:underline" disabled={busy} onClick={() => {
                        const r = window.prompt("Reverse this payment (bounced cheque, wrong company, entered by mistake)? Give a reason:");
                        if (r && r.trim().length >= 5) void run(() => post(`/payments/${p.id}/reverse`, { reason: r }), "Payment reversed.");
                      }}>Reverse</button>) : p.reversed_by_id ? "reversed" : null}</td>
                  </tr>))}
                {a.credit_notes.map((c) => (
                  <tr key={`c${c.id}`}><td className={`${row} whitespace-nowrap`}>{fmtDate(c.created_at)}</td><td className={row}>Credit note {c.credit_no}<span className="block text-xs text-slate-500">{c.invoice_no} · {c.reason}</span></td>
                    <td className={`${row} text-right`}>{formatCents(c.amount_cents)}</td><td /></tr>))}
              </tbody>
            </table>)}
        </div>
        <div>
          <SectionTitle>Emails sent to the company</SectionTitle>
          {a.notices.length === 0 ? <p className="rounded-lg border border-slate-800 p-3 text-slate-400">No emails yet. Turn on automatic emails under Invoicing and emails, or use Resend invoice.</p> : (
            <table className="w-full overflow-hidden rounded-lg border border-slate-800 text-left" data-testid="notices">
              <thead className="bg-slate-900/70 text-slate-400"><tr><th className={`${row} font-normal`}>When</th><th className={`${row} font-normal`}>Subject</th><th className={`${row} font-normal`}>Result</th></tr></thead>
              <tbody className="divide-y divide-slate-800">{a.notices.map((n, k) => (
                <tr key={k}><td className={`${row} whitespace-nowrap`}>{fmtDate(n.at)}</td><td className={row}>{n.subject}<span className="block text-xs text-slate-500">to {n.to}</span></td>
                  <td className={row}>{n.status === "SENT" ? <Badge tone="green">Sent</Badge> : <span title={n.error ?? ""}><Badge tone="red">Failed</Badge></span>}</td></tr>))}</tbody>
            </table>)}
        </div>
      </div>

      <SectionTitle>Internal non-billable grant</SectionTitle>
      <PlatformTenantBillingPanel tenantId={tenantId} grantOnly />

      <SectionTitle>Billing history</SectionTitle>
      <ul className="divide-y divide-slate-800 overflow-hidden rounded-lg border border-slate-800" data-testid="history">
        {a.history.length === 0 ? <li className="p-3 text-slate-400">No billing activity yet.</li> : a.history.map((h, k) => (
          <li key={k} className="flex gap-4 px-3 py-2"><span className="w-28 shrink-0 text-slate-400">{fmtDate(h.at)}</span><span>{historyLine(h)}</span></li>))}
      </ul>
      <p className="mt-2 text-xs text-slate-500">Issued invoices and posted payments are never edited. Corrections are credit notes or reversals, each logged here with who and why.</p>
    </div>
  );
}
