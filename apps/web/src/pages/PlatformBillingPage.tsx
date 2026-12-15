import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import { formatCents, type Overview, type OverviewCompany, type QueueItem } from "../types/platformBilling";
import { fmtDate, methodLabel, stateInfo, title } from "../lib/billingFormat";
import { Badge, Kpi, primaryBtn, SectionTitle } from "../components/billing/Ui";

const FILTERS: [string, string, (c: OverviewCompany) => boolean][] = [
  ["all", "All", () => true],
  ["active", "Active", (c) => c.state === "paid" && !c.cancel_at],
  ["past_due", "Past due", (c) => c.state === "past_due"],
  ["restricted", "Restricted", (c) => c.state === "payment_overdue" || c.state === "trial_ended"],
  ["trial", "Trial", (c) => c.state === "trial" || c.state === "trial_expired"],
  ["cancelling", "Cancelling", (c) => c.state === "paid" && !!c.cancel_at],
];

export default function PlatformBillingPage() {
  const [o, setO] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("all");
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const tab = params.get("tab") === "queue" ? "queue" : "overview";

  useEffect(() => {
    platformAdminJson<Overview>("/platform/billing/overview")
      .then((d) => { setO(d); setError(null); })
      .catch((e) => {
        if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
        setError(e instanceof Error ? e.message : "Failed to load billing");
      });
  }, []);

  const rows = useMemo(() => (o ? o.companies.filter(FILTERS.find((f) => f[0] === filter)![2]) : []), [o, filter]);
  const tabCls = (on: boolean) => `inline-block px-1 pb-2 ${on ? "border-b-2 border-indigo-500 text-white" : "text-slate-400 hover:text-slate-200"}`;

  return (
    <div data-testid="platform-billing">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Billing</h1>
          <p className="mt-1 text-sm text-slate-400">TruckERP subscriptions · all amounts CAD{o ? ` · as of ${fmtDate(o.as_of)}` : ""} · click an account number to open it</p>
        </div>
        <button type="button" className={primaryBtn} onClick={() => nav(PLATFORM.BILLING_RECORD_PAYMENT)}>Record payment</button>
      </div>
      <nav className="mt-4 flex flex-wrap gap-6 border-b border-slate-800 text-sm" aria-label="Billing sections">
        <button type="button" className={tabCls(tab === "overview")} onClick={() => setParams({})}>Overview</button>
        <button type="button" className={tabCls(tab === "queue")} onClick={() => setParams({ tab: "queue" })}>
          Finance queue{o && o.queue.length ? <span className="ml-2 rounded-full bg-amber-900/70 px-2 py-0.5 text-xs text-amber-200" data-testid="queue-count">{o.queue.length}</span> : null}
        </button>
        <Link className="inline-block px-1 pb-2 text-slate-400 hover:text-slate-200" to={PLATFORM.BILLING_SELLER}>Seller and payment details</Link>
        <Link className="inline-block px-1 pb-2 text-slate-400 hover:text-slate-200" to={PLATFORM.BILLING_SETTINGS}>Invoicing and emails</Link>
      </nav>

      {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}
      {!o && !error ? <p className="mt-6 text-sm text-slate-400">Loading…</p> : null}

      {o && tab === "queue" ? <Queue items={o.queue} /> : null}
      {o && tab === "overview" ? (
        <>
          <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Kpi label="Monthly recurring · healthy" value={formatCents(o.kpis.mrr_healthy_cents)} sub={`${o.kpis.mrr_healthy_companies} paid ${o.kpis.mrr_healthy_companies === 1 ? "company" : "companies"} · before tax`} />
            <Kpi label="Monthly recurring · at risk" tone="amber" value={formatCents(o.kpis.mrr_risk_cents)} sub={`${o.kpis.mrr_risk_past_due} past due · ${o.kpis.mrr_risk_restricted} restricted`} />
            <Kpi label="Received this month" value={formatCents(o.kpis.received_month_cents)} sub={`${o.kpis.received_month_entries} ${o.kpis.received_month_entries === 1 ? "entry" : "entries"}`} />
            <Kpi label="Open balance" tone={o.kpis.open_balance_cents ? "red" : undefined} value={formatCents(o.kpis.open_balance_cents)} sub={`${o.kpis.open_invoices} open ${o.kpis.open_invoices === 1 ? "invoice" : "invoices"}`} />
            <Kpi label="Trials" tone="sky" value={String(o.kpis.trials)} sub="Internal companies not counted" />
          </div>

          {o.queue.length ? (
            <div className="mt-6 rounded-lg border border-amber-900/60 bg-amber-950/20 p-4" data-testid="needs-you">
              <p className="text-sm"><strong className="text-white">{o.queue.length} {o.queue.length === 1 ? "item needs" : "items need"} you.</strong>{" "}
                <span className="text-amber-300">{summarize(o.queue)}</span></p>
              <button type="button" className="mt-2 text-amber-300 hover:underline" onClick={() => setParams({ tab: "queue" })}>Open finance queue →</button>
            </div>
          ) : null}

          <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-2">
            <div>
              <SectionTitle>Overdue by age</SectionTitle>
              <table className="w-full overflow-hidden rounded-lg border border-slate-800 text-left text-sm" data-testid="aging">
                <thead className="bg-slate-900/70 text-slate-400"><tr><th className="px-3 py-2 font-normal">Days past due</th><th className="px-3 py-2 font-normal">Companies</th><th className="px-3 py-2 text-right font-normal">Amount</th></tr></thead>
                <tbody className="divide-y divide-slate-800">{o.aging.map((b) => (
                  <tr key={b.key}><td className="px-3 py-2">{b.label}</td><td className="px-3 py-2 text-slate-300">{b.companies.length ? b.companies.join(", ") : "0"}</td>
                    <td className={`px-3 py-2 text-right ${b.key === "current" || !b.cents ? "text-slate-400" : b.key === "1-30" ? "text-amber-300" : "text-rose-300"}`}>{formatCents(b.cents)}</td></tr>))}</tbody>
              </table>
            </div>
            <div>
              <SectionTitle>Trials ending</SectionTitle>
              {o.trials.length === 0 ? <p className="rounded-lg border border-slate-800 p-3 text-sm text-slate-400">No trials running.</p> : (
                <table className="w-full overflow-hidden rounded-lg border border-slate-800 text-left text-sm" data-testid="trials">
                  <thead className="bg-slate-900/70 text-slate-400"><tr><th className="px-3 py-2 font-normal">Company</th><th className="px-3 py-2 font-normal">Ends</th><th className="px-3 py-2 font-normal">Intended</th></tr></thead>
                  <tbody className="divide-y divide-slate-800">{o.trials.map((t) => (
                    <tr key={t.tenant_id}><td className="px-3 py-2"><Link className="text-sky-400 hover:underline" to={PLATFORM.BILLING_ACCOUNT(t.tenant_id)}>{t.name}</Link></td>
                      <td className="px-3 py-2">{fmtDate(t.ends)}{t.state === "trial_expired" ? <span className="block text-xs text-amber-300">grace to {fmtDate(t.grace_ends)}</span> : null}</td>
                      <td className="px-3 py-2 text-slate-300">{title(t.package)}{t.has_terms ? ", price set" : ", no price yet"}</td></tr>))}</tbody>
                </table>)}
              <SectionTitle>Next renewals · 30 days</SectionTitle>
              {o.renewals.length === 0 ? <p className="rounded-lg border border-slate-800 p-3 text-sm text-slate-400">No renewals in the next 30 days.</p> : (
                <table className="w-full overflow-hidden rounded-lg border border-slate-800 text-left text-sm" data-testid="renewals">
                  <thead className="bg-slate-900/70 text-slate-400"><tr><th className="px-3 py-2 font-normal">Company</th><th className="px-3 py-2 font-normal">Date</th><th className="px-3 py-2 text-right font-normal">Amount · method</th></tr></thead>
                  <tbody className="divide-y divide-slate-800">{o.renewals.map((r) => (
                    <tr key={r.tenant_id}><td className="px-3 py-2"><Link className="text-sky-400 hover:underline" to={PLATFORM.BILLING_ACCOUNT(r.tenant_id)}>{r.name}</Link></td>
                      <td className="px-3 py-2">{fmtDate(r.date)}</td><td className="px-3 py-2 text-right">{r.cancelling ? "cancels, no charge" : `${formatCents(r.cents)} · ${methodLabel(r.method)}`}</td></tr>))}</tbody>
                </table>)}
            </div>
          </div>

          <SectionTitle>Companies</SectionTitle>
          <div className="mb-2 flex flex-wrap justify-end gap-2" role="group" aria-label="Filter companies">
            {FILTERS.map(([k, label, fn]) => {
              const n = o.companies.filter(fn).length;
              return <button key={k} type="button" aria-pressed={filter === k} onClick={() => setFilter(k)}
                className={`rounded-full border px-3 py-0.5 text-xs ${filter === k ? "border-indigo-500 bg-indigo-950/70 text-white" : "border-slate-700 text-slate-300 hover:bg-slate-900"}`}>
                {label} <span className="text-slate-400">{n}</span></button>;
            })}
          </div>
          <div className="overflow-x-auto rounded-lg border border-slate-800">
            <table className="min-w-full text-left text-sm" data-testid="companies">
              <thead className="bg-slate-900/70 text-slate-400"><tr>
                {["Account", "Company", "Package", "Trucks / seats", "Status", "Paid through", "Balance", "Pays by"].map((h) => <th key={h} className={`px-3 py-2 font-normal ${h === "Balance" ? "text-right" : ""}`}>{h}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-slate-800">{rows.map((c) => {
                const st = stateInfo(c);
                return (
                  <tr key={c.tenant_id} className="hover:bg-slate-900/40">
                    <td className="px-3 py-3"><Link className="text-sky-400 hover:underline" to={PLATFORM.BILLING_ACCOUNT(c.tenant_id)}>{c.account_no}</Link></td>
                    <td className="px-3 py-3">{c.name}<span className="block text-xs text-slate-500">{c.slug}</span></td>
                    <td className="px-3 py-3">{c.state === "internal" ? "Internal grant" : c.state === "trial" || c.state === "trial_expired" || c.state === "trial_ended" ? `Trial${c.package ? ` · ${title(c.package)}` : ""}` : title(c.package)}</td>
                    <td className="px-3 py-3">{c.units != null && c.state !== "internal" ? `${c.units} / ${c.seats}` : "—"}</td>
                    <td className="px-3 py-3"><Badge tone={st.tone}>{st.label}</Badge>{st.sub ? <span className="block text-xs text-slate-400">{st.sub}</span> : null}</td>
                    <td className="px-3 py-3 whitespace-nowrap">{fmtDate(c.paid_through)}</td>
                    <td className={`px-3 py-3 text-right ${c.balance_cents ? (c.state === "payment_overdue" ? "text-rose-300" : "text-amber-300") : "text-slate-400"}`}>{c.state === "internal" ? "—" : formatCents(c.balance_cents)}</td>
                    <td className="px-3 py-3">{c.state === "internal" ? "—" : methodLabel(c.pays_by)}</td>
                  </tr>);
              })}</tbody>
            </table>
            {rows.length === 0 ? <p className="p-3 text-sm text-slate-400">No companies match.</p> : null}
          </div>
        </>
      ) : null}
    </div>
  );
}

function summarize(q: QueueItem[]): string {
  const n: Record<string, number> = {};
  for (const i of q) n[i.kind] = (n[i.kind] ?? 0) + 1;
  const names: [string, string][] = [["restricted", "restricted"], ["overdue", "overdue invoice"], ["trial_grace", "trial in grace"], ["trial_ending", "trial ending"], ["invoice_due", "invoice to issue"],
    ["credit", "credit to review"], ["email_failed", "failed email"], ["seller", "seller details"]];
  return names.filter(([k]) => n[k]).map(([k, l]) => `${n[k]} ${l}${n[k] > 1 && k !== "restricted" && k !== "seller" ? "s" : ""}`).join(" · ");
}

function Queue({ items }: { items: QueueItem[] }) {
  if (items.length === 0) return <p className="mt-6 rounded-lg border border-slate-800 p-4 text-sm text-slate-300" data-testid="queue-empty">Nothing needs you right now. Overdue invoices, trials ending, restricted companies and failed emails will appear here.</p>;
  const tone = (s: number) => (s <= 1 ? "red" : s === 2 ? "amber" : "slate") as "red" | "amber" | "slate";
  return (
    <ul className="mt-6 divide-y divide-slate-800 rounded-lg border border-slate-800" data-testid="queue">
      {items.map((i, n) => (
        <li key={n} className="flex flex-wrap items-center justify-between gap-3 p-3 text-sm">
          <div className="min-w-0">
            <Badge tone={tone(i.severity)}>{i.kind.replace("_", " ")}</Badge>{" "}
            {i.company ? <Link className="ml-1 text-sky-400 hover:underline" to={PLATFORM.BILLING_ACCOUNT(i.tenant_id!)}>{i.account_no} · {i.company}</Link> : <span className="ml-1 text-slate-300">Billing setup</span>}
            <p className="mt-1 text-slate-300">{i.text}</p>
          </div>
          <Link className="rounded border border-slate-600 px-3 py-1 text-slate-200 hover:bg-slate-800" to={i.href}>{i.cta}</Link>
        </li>))}
    </ul>
  );
}
