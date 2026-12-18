import { useState } from "react";
import { Link } from "react-router-dom";
import { clsx } from "clsx";
import StatusButton from "./StatusButton";
import { OWNERSHIP_OPTIONS } from "../../lib/fleetForm";
import type { ExpiryAlert } from "../../lib/fleetExpiry";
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

const ALERT_CLS: Record<ExpiryAlert["level"], string> = {
  red: "bg-red-500/20 text-red-300",
  amber: "bg-amber-500/20 text-amber-300",
  grey: "bg-[var(--trk-border)] text-[var(--trk-text-muted)]",
};

/**
 * Full-width bar under the title (owner 2026-12-18): unit #, the list's StatusButton, year make model, plate, ownership, and the
 * expiry warnings (red, amber, grey; or "All documents current"). SAVED values only, never live typing. Asset type is not shown.
 */
export function UnitHeaderBar({ kind, unit, alerts, onStatusChanged }: { kind: RegistrationKind; unit: SummaryUnit; alerts: ExpiryAlert[]; onStatusChanged: () => void }) {
  const u = unit as SummaryUnit & { plate_region?: string | null };
  const name = [u.year, u.make, u.model].filter(Boolean).join(" ");
  const plate = [u.plate_number, u.plate_region].filter(Boolean).join(", ");
  const ownership = OWNERSHIP_OPTIONS.find((o) => o.value === u.ownership_type)?.label ?? u.ownership_type ?? "—";
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-[var(--trk-border)] px-4 py-2" aria-label="Summary" role="region">
      <div className="flex items-center gap-2.5">
        <span className="text-[26px] font-bold leading-none text-[var(--trk-text)]" data-testid="summary-unit">{u.unit_number}</span>
        <StatusButton kind={kind} id={u.id} unit={u.unit_number} status={u.status ?? "active"} onChanged={onStatusChanged} />
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
        <span className="font-semibold text-[var(--trk-text)]" data-testid="summary-name">{name || "—"}</span>
        <span><em className="mr-1 not-italic text-[var(--trk-text-muted)]">Plate</em><span className="text-[var(--trk-text)]">{plate || "—"}</span></span>
        <span><em className="mr-1 not-italic text-[var(--trk-text-muted)]">Ownership</em><span className="text-[var(--trk-text)]">{ownership}</span></span>
      </div>
      <div className="ml-auto flex flex-wrap items-center gap-1.5" aria-label="Expiry warnings">
        {alerts.length === 0 ? (
          <span className="rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs font-semibold text-emerald-300">● All documents current</span>
        ) : alerts.map((a) => (
          <span key={a.name} data-level={a.level} className={clsx("rounded-full px-2.5 py-1 text-xs font-semibold", ALERT_CLS[a.level])}>● {a.text}</span>
        ))}
      </div>
    </div>
  );
}

export type UnitTab = "details" | "assignment" | "change";
const TABS: { id: UnitTab; label: string }[] = [
  { id: "details", label: "Details" },
  { id: "assignment", label: "Assignment history" },
  { id: "change", label: "Change history" },
];

/** Page header: ← Fleet, title, tabs, Cancel / Save. */
export function UnitHeader({ title, tab, onTab, onBack, onCancel, saving, formId, saveLabel = "Save", savingLabel = "Saving…", showTabs = true }: {
  title: string; tab: UnitTab; onTab: (t: UnitTab) => void; onBack: () => void; onCancel: () => void; saving: boolean; formId: string;
  saveLabel?: string; savingLabel?: string; showTabs?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
      <Link to="/fleet" onClick={(e) => { e.preventDefault(); onBack(); }} className="text-sm text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]">← Fleet</Link>
      <h1 className="text-xl font-semibold text-[var(--trk-text)]">{title}</h1>
      {showTabs && <div className="ml-2 flex gap-5" role="tablist">
        {TABS.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} onClick={() => onTab(t.id)}
            className={clsx("border-b-2 py-1 text-sm", tab === t.id ? "border-[var(--trk-heading)] text-[var(--trk-text)]" : "border-transparent text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]")}>
            {t.label}
          </button>
        ))}
      </div>}
      <div className="ml-auto flex gap-2">
        <button type="button" onClick={onCancel} className="rounded border border-[var(--trk-border-strong)] px-4 py-1.5 text-sm text-[var(--trk-text-muted)] hover:bg-[var(--trk-border)]">Cancel</button>
        <button type="submit" form={formId} disabled={saving} className="rounded bg-[var(--trk-heading)] px-4 py-1.5 text-sm font-medium text-[var(--trk-bg)] disabled:opacity-50">{saving ? savingLabel : saveLabel}</button>
      </div>
    </div>
  );
}
