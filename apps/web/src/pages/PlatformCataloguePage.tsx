import { useCallback, useEffect, useState } from "react";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import { centsToDollars, dollarsToCents, type CatalogueList, type CatalogueVersion, type PriceLine } from "../types/platformBilling";

type Row = { package_code: string; offered: boolean; monthly: string; annual: string; units: string; seats: string; extraUnit: string; extraSeat: string };
const LABEL: Record<string, string> = { BASIC: "Basic", PRO: "Pro", ENTERPRISE: "Enterprise" };
const input = "w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-sm text-slate-100";

function rowsFrom(packages: string[], v: CatalogueVersion | undefined): Row[] {
  return packages.map((code) => {
    const l = v?.lines.find((x) => x.package_code === code);
    return {
      package_code: code, offered: l ? l.offered : true, monthly: centsToDollars(l?.monthly_cents ?? null), annual: centsToDollars(l?.annual_cents ?? null),
      units: String(l?.included_units ?? 0), seats: String(l?.included_seats ?? 0),
      extraUnit: centsToDollars(l?.extra_unit_cents ?? null), extraSeat: centsToDollars(l?.extra_seat_cents ?? null),
    };
  });
}

function money(c: number | null) {
  return c == null ? "—" : `$${(c / 100).toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;   // $1,200.00
}
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
/** What a plan includes. A quote-only plan with nothing set shows "custom", never "0 trucks, 0 seats". */
function includes(l: { monthly_cents: number | null; included_units: number; included_seats: number }) {
  if (l.monthly_cents == null && l.included_units === 0 && l.included_seats === 0) return "custom";
  return `${plural(l.included_units, "truck", "trucks")}, ${plural(l.included_seats, "seat", "seats")}`;
}

export default function PlatformCataloguePage() {
  const [data, setData] = useState<CatalogueList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [trialDays, setTrialDays] = useState("14");
  const [note, setNote] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [publishReason, setPublishReason] = useState<Record<number, string>>({});

  const guard = async <T,>(fn: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true); setMsg(null);
    try { return await fn(); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return undefined; }
      setMsg(e instanceof Error ? e.message : "Request failed"); return undefined;
    } finally { setBusy(false); }
  };

  const load = useCallback(async () => {
    try { setData(await platformAdminJson<CatalogueList>("/platform/billing/catalogue")); setError(null); }
    catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
      setError(e instanceof Error ? e.message : "Failed to load the catalogue");
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const current = data?.versions.find((v) => v.id === data.current_version_id);

  const startDraft = () => {
    if (!data) return;
    setTrialDays(String(current?.trial_days ?? data.default_trial_days));
    setNote(""); setRows(rowsFrom(data.packages, current)); setEditing(true); setMsg(null);
  };

  const saveDraft = () => guard(async () => {
    const lines: PriceLine[] = rows.map((r) => ({
      package_code: r.package_code, offered: r.offered, monthly_cents: dollarsToCents(r.monthly), annual_cents: dollarsToCents(r.annual),
      included_units: parseInt(r.units || "0", 10), included_seats: parseInt(r.seats || "0", 10),
      extra_unit_cents: dollarsToCents(r.extraUnit), extra_seat_cents: dollarsToCents(r.extraSeat),
    }));
    await platformAdminJson("/platform/billing/catalogue/versions", { method: "POST", body: JSON.stringify({ trial_days: parseInt(trialDays, 10), note, lines }) });
    setEditing(false); setMsg("Draft saved. Review it below, then publish it with a reason."); await load();
  });

  const publish = (v: CatalogueVersion) => guard(async () => {
    await platformAdminJson(`/platform/billing/catalogue/versions/${v.id}/publish`, { method: "POST", body: JSON.stringify({ reason: publishReason[v.id] ?? "" }) });
    setMsg(`Version ${v.version_no} is now the published price list.`); await load();
  });

  const remove = (v: CatalogueVersion) => guard(async () => {
    await platformAdminJson(`/platform/billing/catalogue/versions/${v.id}`, { method: "DELETE" });
    await load();
  });

  const setRow = (i: number, patch: Partial<Row>) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  return (
    <div className="space-y-6" data-testid="platform-catalogue">
      <div>
        <h1 className="text-xl font-semibold text-white">Prices and trial</h1>
        <p className="mt-1 text-sm text-slate-400">
          Prices and the trial length are set here, not in code. A published version never changes: to change a price, make a new version and publish it.
          Nothing is charged yet; this list is what billing will use.
        </p>
      </div>
      {error && <p className="text-sm text-red-400">{error}</p>}
      {msg && <p className="text-sm text-amber-300" data-testid="catalogue-msg">{msg}</p>}

      {data && (
        <section className="rounded border border-slate-800 p-4">
          <h2 className="font-medium text-white">In force now</h2>
          {current ? (
            <p className="mt-1 text-sm text-slate-300">Version {current.version_no} · trial {current.trial_days} days · published {current.published_at?.slice(0, 10)} by {current.published_by}</p>
          ) : (
            <p className="mt-1 text-sm text-slate-300" data-testid="catalogue-none">
              No price list published yet. New companies get the default {data.default_trial_days}-day trial until you publish one.
            </p>
          )}
          {!editing && <button type="button" disabled={busy} onClick={startDraft} className="mt-3 rounded bg-sky-700 px-3 py-1.5 text-sm text-white hover:bg-sky-600 disabled:opacity-50">
            {current ? "New version from this one" : "Create the first price list"}
          </button>}
        </section>
      )}

      {editing && (
        <section className="rounded border border-sky-800 p-4 space-y-3" data-testid="catalogue-editor">
          <label className="block text-sm text-slate-300">Free trial length (days, 1 to 90)
            <input className={`${input} ml-2`} value={trialDays} onChange={(e) => setTrialDays(e.target.value)} inputMode="numeric" aria-label="Trial days" />
          </label>
          <table className="text-sm text-slate-300">
            <thead><tr className="text-left text-slate-400">
              <th className="pr-3">Package</th><th className="pr-3">Offered</th><th className="pr-3">Monthly $</th><th className="pr-3">Annual $</th>
              <th className="pr-3">Trucks incl.</th><th className="pr-3">Office seats incl.</th><th className="pr-3">Extra truck $/mo</th><th>Extra seat $/mo</th>
            </tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={r.package_code}>
                <td className="pr-3 py-1">{LABEL[r.package_code] ?? r.package_code}</td>
                <td className="pr-3"><input type="checkbox" checked={r.offered} onChange={(e) => setRow(i, { offered: e.target.checked })} aria-label={`${r.package_code} offered`} /></td>
                <td className="pr-3"><input className={input} value={r.monthly} onChange={(e) => setRow(i, { monthly: e.target.value })} aria-label={`${r.package_code} monthly`} placeholder={r.package_code === "ENTERPRISE" ? "quote" : ""} /></td>
                <td className="pr-3"><input className={input} value={r.annual} onChange={(e) => setRow(i, { annual: e.target.value })} aria-label={`${r.package_code} annual`} /></td>
                <td className="pr-3"><input className={input} value={r.units} onChange={(e) => setRow(i, { units: e.target.value })} aria-label={`${r.package_code} trucks`} /></td>
                <td className="pr-3"><input className={input} value={r.seats} onChange={(e) => setRow(i, { seats: e.target.value })} aria-label={`${r.package_code} seats`} /></td>
                <td className="pr-3"><input className={input} value={r.extraUnit} onChange={(e) => setRow(i, { extraUnit: e.target.value })} aria-label={`${r.package_code} extra truck`} /></td>
                <td><input className={input} value={r.extraSeat} onChange={(e) => setRow(i, { extraSeat: e.target.value })} aria-label={`${r.package_code} extra seat`} /></td>
              </tr>))}</tbody>
          </table>
          <p className="text-xs text-slate-500">Amounts in CAD before tax. Leave a box empty for "not charged". Enterprise may be left without a monthly price (quote only).</p>
          <label className="block text-sm text-slate-300">Note (optional)
            <input className="ml-2 w-96 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-sm text-slate-100" value={note} onChange={(e) => setNote(e.target.value)} aria-label="Note" />
          </label>
          <div className="flex gap-2">
            <button type="button" disabled={busy} onClick={() => void saveDraft()} className="rounded bg-sky-700 px-3 py-1.5 text-sm text-white hover:bg-sky-600 disabled:opacity-50">Save as draft</button>
            <button type="button" disabled={busy} onClick={() => setEditing(false)} className="rounded px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800">Cancel</button>
          </div>
        </section>
      )}

      {data && data.versions.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-medium text-white">All versions</h2>
          {data.versions.map((v) => (
            <div key={v.id} className="rounded border border-slate-800 p-3 text-sm text-slate-300" data-testid={`version-${v.version_no}`}>
              <div className="flex items-center gap-3">
                <span className="font-medium text-white">Version {v.version_no}</span>
                <span className={`rounded px-1.5 text-xs ${v.status === "PUBLISHED" ? "bg-emerald-900 text-emerald-200" : v.status === "DRAFT" ? "bg-amber-900 text-amber-200" : "bg-slate-800 text-slate-400"}`}>{v.status}</span>
                <span>trial {v.trial_days} days</span>
                <span className="text-slate-500">made by {v.created_by} {v.created_at.slice(0, 10)}</span>
              </div>
              {v.note && <p className="mt-1 text-slate-400">{v.note}</p>}
              <table className="mt-2"><tbody>{v.lines.map((l) => (
                <tr key={l.package_code}>
                  <td className="pr-4">{LABEL[l.package_code] ?? l.package_code}</td>
                  <td className="pr-4">{l.offered ? "offered" : "not offered"}</td>
                  <td className="pr-4">{l.monthly_cents == null ? (l.offered ? "quote" : "—") : `${money(l.monthly_cents)}/mo`}</td>
                  <td className="pr-4">{l.annual_cents == null ? "" : `${money(l.annual_cents)}/yr`}</td>
                  <td className="pr-4">{includes(l)}</td>
                  <td>{l.extra_unit_cents != null ? `+${money(l.extra_unit_cents)}/truck` : ""} {l.extra_seat_cents != null ? `+${money(l.extra_seat_cents)}/seat` : ""}</td>
                </tr>))}</tbody></table>
              {v.status === "PUBLISHED" && v.publish_reason && <p className="mt-1 text-slate-500">Published {v.published_at?.slice(0, 10)} by {v.published_by}: {v.publish_reason}</p>}
              {v.status === "DRAFT" && (
                <div className="mt-2 flex items-center gap-2">
                  <input className="w-80 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-sm text-slate-100" placeholder="Reason for publishing (required)"
                    value={publishReason[v.id] ?? ""} onChange={(e) => setPublishReason((p) => ({ ...p, [v.id]: e.target.value }))} aria-label={`Publish reason ${v.version_no}`} />
                  <button type="button" disabled={busy || (publishReason[v.id] ?? "").trim().length < 5} onClick={() => void publish(v)}
                    className="rounded bg-emerald-700 px-3 py-1 text-white hover:bg-emerald-600 disabled:opacity-50">Publish</button>
                  <button type="button" disabled={busy} onClick={() => void remove(v)} className="rounded px-3 py-1 text-slate-300 hover:bg-slate-800">Delete draft</button>
                </div>
              )}
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
