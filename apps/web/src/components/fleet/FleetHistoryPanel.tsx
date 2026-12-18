import { useEffect, useState } from "react";
import { listAuditEventsByEntity, type AuditEventRow } from "../../api";
import { formatAuditValue, formatLoadAuditActor } from "../../loadWorkspace/loadAuditLabels";
import { statusLabel } from "../../lib/fleetForm";

const ACTION_LABELS: Record<string, string> = { created: "Added", updated: "Edited", status_changed: "Status changed" };
const fieldLabel = (key: string) => key.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

function show(field: string, v: unknown): string {
  if (field === "status" && typeof v === "string") return statusLabel(v);
  return v === null || v === undefined || v === "" ? "empty" : formatAuditValue(v);
}

/** Who changed what and when, for one truck or trailer. Visible to everyone for now; RBAC later (owner 2026-12-18). */
export default function FleetHistoryPanel({ kind, id }: { kind: "truck" | "trailer"; id: number }) {
  const [rows, setRows] = useState<AuditEventRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    listAuditEventsByEntity(kind, String(id), { limit: 100 })
      .then((r) => live && setRows(Array.isArray(r) ? r : []))
      .catch(() => live && setError("Could not load the history."));
    return () => { live = false; };
  }, [kind, id]);

  if (error) return <p role="alert" className="text-xs text-red-500">{error}</p>;
  if (!rows) return <p className="text-xs text-[var(--trk-text-muted)]">Loading history…</p>;
  if (rows.length === 0) return <p className="text-xs text-[var(--trk-text-muted)]">No changes recorded yet.</p>;
  return (
    <ul className="space-y-3 text-xs" aria-label={`${kind} history`}>
      {rows.map((r) => (
        <li key={r.id} className="border-l-2 border-[var(--trk-border-strong)] pl-3">
          <div className="font-semibold text-[var(--trk-text)]">{ACTION_LABELS[r.action] ?? r.action}</div>
          <div className="text-[var(--trk-text-muted)]">{new Date(r.event_at).toLocaleString()} · {formatLoadAuditActor(r)}</div>
          {r.reason_note && <div className="text-[var(--trk-text)]">Reason: {r.reason_note}</div>}
          {r.action !== "created" && (
            <ul className="mt-1 space-y-0.5">
              {Object.entries(r.changed_fields).map(([f, c]) => (
                <li key={f}>{fieldLabel(f)}: {c.redacted ? "changed" : <>{show(f, c.before)} → <strong>{show(f, c.after)}</strong></>}</li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  );
}
