import type { TripAssignmentConflictRecord } from "@/dispatch/tripAssignmentOperationalConflict";

type Props = {
  open: boolean;
  conflicts: TripAssignmentConflictRecord[];
  busy?: boolean;
  onCancel: () => void;
  onProceed: (reason: string) => void;
};

export default function DispatcherOperationalConflictDialog({
  open,
  conflicts,
  busy = false,
  onCancel,
  onProceed,
}: Props) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="dispatcher-operational-conflict-title"
      data-testid="dispatcher-operational-conflict-dialog"
    >
      <div className="max-h-[85vh] w-full max-w-lg overflow-y-auto rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] p-4 shadow-xl">
        <h2
          id="dispatcher-operational-conflict-title"
          className="text-sm font-semibold text-[var(--trk-text)]"
        >
          Operational conflict
        </h2>
        <p className="mt-1 text-[11px] text-[var(--trk-text-muted)]">
          Review the conflict below. Proceeding records your override and updates this trip assignment
          only — it does not change load custody or physical equipment unless you confirm that separately.
        </p>
        <ul className="mt-3 space-y-2">
          {conflicts.map((c) => (
            <li
              key={c.conflict_key}
              className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-1.5 text-[11px] text-[var(--trk-text)]"
            >
              <div className="font-semibold uppercase tracking-wide text-[10px] text-amber-200/90">
                {c.resource}
                {c.resource_id != null ? ` #${c.resource_id}` : ""}
                {c.peer_trip_number
                  ? ` · Trip ${c.peer_trip_number}`
                  : c.peer_trip_id != null
                    ? ` · Trip #${c.peer_trip_id}`
                    : ""}
                {c.physical_truck_id != null ? ` · Physical truck #${c.physical_truck_id}` : ""}
              </div>
              <p className="mt-0.5">{c.message}</p>
            </li>
          ))}
        </ul>
        <label className="mt-3 block text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
          Reason (required)
          <textarea
            className="mt-1 w-full rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] px-2 py-1.5 text-[12px] text-[var(--trk-text)]"
            rows={2}
            minLength={3}
            maxLength={500}
            disabled={busy}
            id="dispatcher-operational-override-reason"
            placeholder="Why is this assignment acceptable?"
          />
        </label>
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            disabled={busy}
            className="rounded border border-[var(--trk-border)] px-3 py-1.5 text-[11px] font-semibold text-[var(--trk-text-muted)]"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={busy}
            data-testid="dispatcher-operational-proceed"
            className="rounded border border-amber-500/60 bg-amber-600/20 px-3 py-1.5 text-[11px] font-semibold text-amber-100"
            onClick={() => {
              const el = document.getElementById(
                "dispatcher-operational-override-reason",
              ) as HTMLTextAreaElement | null;
              const reason = el?.value?.trim() ?? "";
              if (reason.length < 3) return;
              onProceed(reason);
            }}
          >
            {busy ? "Proceeding…" : "Proceed anyway"}
          </button>
        </div>
      </div>
    </div>
  );
}
