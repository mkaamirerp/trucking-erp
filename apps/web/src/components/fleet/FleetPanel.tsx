import { backdropClosesPanel, mayClose } from "../../lib/fleetPanel";

/** Right-side Add panel: outside clicks never close it, closing asks first when something was typed, Save is at top and bottom. */
export default function FleetPanel({
  title,
  formId,
  dirty,
  onDirty,
  onCancel,
  onSubmit,
  saving,
  saveLabel,
  savingLabel,
  error,
  children,
}: {
  title: string;
  formId: string;
  dirty: boolean;
  onDirty: () => void;
  onCancel: () => void;
  onSubmit: (e: React.FormEvent) => void;
  saving: boolean;
  saveLabel: string;
  savingLabel: string;
  error: string | null;
  children: React.ReactNode;
}) {
  const requestClose = () => {
    if (mayClose(dirty, (m) => window.confirm(m))) onCancel();
  };
  const saveBtn =
    "px-4 py-2 rounded bg-[var(--trk-heading)] text-[var(--trk-bg)] text-sm font-medium hover:bg-[var(--trk-heading)] disabled:opacity-50";
  return (
    <div
      className="fixed inset-0 z-50 flex"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onKeyDown={(e) => e.key === "Escape" && requestClose()}
    >
      <div
        className="absolute inset-0 z-0 bg-black/50"
        data-testid="fleet-panel-backdrop"
        onClick={() => backdropClosesPanel() && requestClose()}
      />
      <div className="relative z-10 ml-auto w-full max-w-xl bg-[var(--trk-bg)] border-l border-[var(--trk-border)] shadow-xl flex flex-col h-full overflow-hidden">
        <div className="flex items-center justify-between gap-3 px-6 py-4 border-b border-[var(--trk-border)] shrink-0">
          <h2 className="text-lg font-semibold text-[var(--trk-text)]">{title}</h2>
          <div className="flex items-center gap-2">
            <button type="submit" form={formId} disabled={saving} className={saveBtn} data-testid="save-top">
              {saving ? savingLabel : saveLabel}
            </button>
            <button
              type="button"
              onClick={requestClose}
              className="p-2 text-[var(--trk-text-muted)] hover:text-[var(--trk-text)] rounded hover:bg-[var(--trk-border)]"
              aria-label="Close"
            >
              ✕
            </button>
          </div>
        </div>
        <form
          id={formId}
          onSubmit={onSubmit}
          onChange={onDirty}
          onInput={onDirty}
          className="flex flex-col min-h-0 overflow-y-auto"
        >
          {children}
          {error && <div className="px-6 py-2 text-sm text-red-400">{error}</div>}
          <div className="flex gap-3 px-6 py-4 border-t border-[var(--trk-border)] shrink-0 bg-[var(--trk-bg)]">
            <button type="submit" disabled={saving} className={saveBtn} data-testid="save-bottom">
              {saving ? savingLabel : saveLabel}
            </button>
            <button
              type="button"
              onClick={requestClose}
              className="px-4 py-2 rounded border border-[var(--trk-border-strong)] text-[var(--trk-text-muted)] text-sm hover:bg-[var(--trk-border)]"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
