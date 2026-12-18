import { useState } from "react";
import { Link } from "react-router-dom";
import { clsx } from "clsx";
import StatusButton from "./StatusButton";
import { OWNERSHIP_OPTIONS } from "../../lib/fleetForm";
import type { RegistrationKind } from "../../api";

/** One boxed section of a unit page. */
export function Sec({ title, aside, children }: { title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface,var(--trk-bg))] px-3 py-2" aria-label={title}>
      <h2 className="mb-1 flex flex-wrap items-center gap-3 text-sm font-semibold text-[var(--trk-text)]">{title}{aside}</h2>
      <div className="space-y-1 [&_label]:mb-0.5">{children}</div>
    </section>
  );
}

/** A row of fields with explicit column widths, e.g. "minmax(0,1fr) 76px 76px". */
export function Cells({ cols, children }: { cols: string; children: React.ReactNode }) {
  return <div className="grid gap-2 [&_label]:mb-0.5" style={{ gridTemplateColumns: cols }}>{children}</div>;
}

export function VinCopy({ value, children }: { value: string; children: React.ReactNode }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard not available: the field is still selectable */
    }
  };
  return (
    <div className="relative">
      {children}
      <button type="button" onClick={() => void copy()} aria-label={copied ? "VIN copied" : "Copy VIN"} title={copied ? "Copied" : "Copy VIN"}
        className={clsx("absolute right-1 top-[1.45rem] flex h-6 w-7 items-center justify-center rounded hover:bg-[var(--trk-border)]", copied ? "text-emerald-400" : "text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]")}>
        {copied ? (
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12l5 5L20 7" /></svg>
        ) : (
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2" /><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" /></svg>
        )}
      </button>
    </div>
  );
}

export type SummaryUnit = {
  id: number;
  unit_number: string;
  status?: string | null;
  year?: number | null;
  make?: string | null;
  model?: string | null;
  plate_number?: string | null;
  ownership_type?: string | null;
  insurance_expiry?: string | null;
};

/** Left panel: SAVED values only (never live typing). The pill is the same StatusButton the list uses. */
export function SummaryPanel({ kind, unit, typeLabel, typeValue, onStatusChanged }: {
  kind: RegistrationKind; unit: SummaryUnit; typeLabel: string; typeValue: string | null | undefined; onStatusChanged: () => void;
}) {
  const u = unit as SummaryUnit & { plate_region?: string | null };
  const name = [u.year, u.make, u.model].filter(Boolean).join(" ");
  const plate = [u.plate_number, u.plate_region].filter(Boolean).join(", ");
  const ownership = OWNERSHIP_OPTIONS.find((o) => o.value === u.ownership_type)?.label ?? u.ownership_type ?? "—";
  const expiry = u.insurance_expiry ? new Date(`${u.insurance_expiry.slice(0, 10)}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : null;
  const rows: [string, React.ReactNode][] = [
    ["Plate", plate || "—"],
    [typeLabel, typeValue ? String(typeValue).replace(/_/g, " ") : "—"],
    ["Ownership", ownership],
    ["Insurance expiry", expiry ?? <span className="text-amber-400">Not set</span>],
  ];
  return (
    <aside className="w-full shrink-0 self-start rounded-lg border border-[var(--trk-border)] p-3.5 md:sticky md:top-3 md:w-[230px]" aria-label="Summary">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[28px] font-bold leading-none text-[var(--trk-text)]" data-testid="summary-unit">{u.unit_number}</span>
        <StatusButton kind={kind} id={u.id} unit={u.unit_number} status={u.status ?? "active"} onChanged={onStatusChanged} />
      </div>
      <div className="mt-1 text-sm text-[var(--trk-text-muted)]" data-testid="summary-name">{name || "—"}</div>
      <dl className="mt-3 text-[13px]">
        {rows.map(([k, v]) => (
          <div key={k} className="flex justify-between gap-2 border-t border-[var(--trk-border)] py-1.5">
            <dt className="text-[var(--trk-text-muted)]">{k}</dt>
            <dd className="text-right text-[var(--trk-text)]">{v}</dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}

export type UnitTab = "details" | "assignment" | "change";
const TABS: { id: UnitTab; label: string }[] = [
  { id: "details", label: "Details" },
  { id: "assignment", label: "Assignment history" },
  { id: "change", label: "Change history" },
];

/** Page header: ← Fleet, title, tabs, Cancel / Save. */
export function UnitHeader({ title, tab, onTab, onBack, onCancel, saving, formId }: {
  title: string; tab: UnitTab; onTab: (t: UnitTab) => void; onBack: () => void; onCancel: () => void; saving: boolean; formId: string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
      <Link to="/fleet" onClick={(e) => { e.preventDefault(); onBack(); }} className="text-sm text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]">← Fleet</Link>
      <h1 className="text-xl font-semibold text-[var(--trk-text)]">{title}</h1>
      <div className="ml-2 flex gap-5" role="tablist">
        {TABS.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} onClick={() => onTab(t.id)}
            className={clsx("border-b-2 py-1 text-sm", tab === t.id ? "border-[var(--trk-heading)] text-[var(--trk-text)]" : "border-transparent text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]")}>
            {t.label}
          </button>
        ))}
      </div>
      <div className="ml-auto flex gap-2">
        <button type="button" onClick={onCancel} className="rounded border border-[var(--trk-border-strong)] px-4 py-1.5 text-sm text-[var(--trk-text-muted)] hover:bg-[var(--trk-border)]">Cancel</button>
        <button type="submit" form={formId} disabled={saving} className="rounded bg-[var(--trk-heading)] px-4 py-1.5 text-sm font-medium text-[var(--trk-bg)] disabled:opacity-50">{saving ? "Saving…" : "Save"}</button>
      </div>
    </div>
  );
}
