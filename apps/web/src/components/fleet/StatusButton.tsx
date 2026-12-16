import { useState } from "react";
import { clsx } from "clsx";
import { changeFleetStatus, getFleetStatusHistory, type FleetStatusChange, type RegistrationKind } from "../../api";
import { FLEET_STATUS_OPTIONS, statusLabel } from "../../lib/fleetForm";
import { FORM_INPUT_CLS } from "./FormField";
import { errorText } from "./errorText";

/** The status pill: click to change it. A reason is required and every change is kept (owner 2026-12-16). */
export default function StatusButton({ kind, id, unit, status, onChanged }: { kind: RegistrationKind; id: number; unit: string; status: string; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [next, setNext] = useState(status);
  const [reason, setReason] = useState("");
  const [history, setHistory] = useState<FleetStatusChange[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const show = () => {
    setOpen(true); setNext(status); setReason(""); setError(null); setHistory([]);
    getFleetStatusHistory(kind, id).then((h) => setHistory(Array.isArray(h) ? h : [])).catch(() => setError("Could not load the history."));
  };
  const save = async () => {
    setBusy(true); setError(null);
    try {
      await changeFleetStatus(kind, id, next, reason.trim());
      setOpen(false);
      onChanged();
    } catch (e) {
      setError(errorText(e, "Could not change the status."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button type="button" onClick={show} title="Change status" aria-label={`Status of ${unit}: ${statusLabel(status)}. Change`}
        className={clsx("px-2 py-0.5 rounded text-xs underline-offset-2 hover:underline",
          status === "active" ? "bg-emerald-500/20 text-emerald-300" : status === "out_of_service" ? "bg-[var(--trk-surface-2)] text-[var(--trk-text-muted)]" : "bg-amber-500/20 text-amber-300")}>
        {statusLabel(status)} ▾
      </button>
      {open && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 px-4" role="dialog" aria-modal="true" aria-label={`Status of ${unit}`}>
          <div className="w-full max-w-md rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] p-5 text-left text-sm text-[var(--trk-text)] shadow-xl">
            <h3 className="text-base font-semibold">Status of {unit}</h3>
            <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="New status">
              {FLEET_STATUS_OPTIONS.map((o) => (
                <button key={o.value} type="button" aria-pressed={next === o.value} onClick={() => setNext(o.value)}
                  className={clsx("rounded border px-3 py-1", next === o.value ? "border-[var(--trk-heading)] text-[var(--trk-heading)]" : "border-[var(--trk-border)]")}>
                  {o.label}
                </button>
              ))}
            </div>
            <label className="mt-3 block text-xs text-[var(--trk-text-muted)]">Reason (required)
              <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} maxLength={1000} className={`${FORM_INPUT_CLS} mt-1`} aria-label="Reason" />
            </label>
            {error && <p role="alert" className="mt-2 text-red-500">{error}</p>}
            <div className="mt-3 flex gap-3">
              <button type="button" disabled={busy || next === status || reason.trim().length < 3} onClick={() => void save()} className="rounded bg-[var(--trk-heading)] px-4 py-2 font-medium text-[var(--trk-bg)] disabled:opacity-50">Change status</button>
              <button type="button" onClick={() => setOpen(false)} className="rounded border border-[var(--trk-border-strong)] px-4 py-2">Close</button>
            </div>
            <h4 className="mt-4 text-xs font-semibold text-[var(--trk-text-muted)]">History</h4>
            {history.length === 0 ? <p className="mt-1 text-xs text-[var(--trk-text-muted)]">No changes recorded.</p> : (
              <ul className="mt-1 max-h-40 space-y-2 overflow-y-auto text-xs">
                {history.map((h, i) => (
                  <li key={i}>{statusLabel(h.from)} → <strong>{statusLabel(h.to)}</strong>: {h.reason}
                    <span className="block text-[var(--trk-text-muted)]">{new Date(h.at).toLocaleString()}{h.by ? ` · ${h.by}` : ""}</span></li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </>
  );
}
