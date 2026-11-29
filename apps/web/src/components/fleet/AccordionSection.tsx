import { useRef } from "react";

/** One accordion section: title toggles it; the pencil icon always opens it and moves focus to its first field. */
export default function AccordionSection({
  id,
  title,
  open,
  onToggle,
  onEdit,
  note,
  children,
}: {
  id: string;
  title: string;
  open: boolean;
  onToggle: () => void;
  onEdit: () => void;
  note?: string;
  children: React.ReactNode;
}) {
  const body = useRef<HTMLDivElement>(null);
  return (
    <section className="rounded border border-[var(--trk-border)]" data-accordion={id}>
      <div className="flex items-center justify-between px-4 py-3">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={open}
          aria-controls={`acc-${id}`}
          className="flex-1 text-left text-xs font-semibold uppercase tracking-wide text-[var(--trk-heading)]"
        >
          <span aria-hidden="true" className="inline-block w-4">{open ? "▾" : "▸"}</span>
          {title}
          {note && <span className="ml-2 font-normal normal-case tracking-normal text-[var(--trk-text-muted)]">{note}</span>}
        </button>
        <button
          type="button"
          aria-label={`Edit ${title}`}
          title={`Edit ${title}`}
          onClick={() => {
            onEdit();
            setTimeout(() => body.current?.querySelector<HTMLElement>("input,select,textarea")?.focus(), 0);
          }}
          className="ml-2 p-1.5 rounded text-[var(--trk-text-muted)] hover:text-[var(--trk-text)] hover:bg-[var(--trk-border)]"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 20h9" />
            <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
          </svg>
        </button>
      </div>
      <div id={`acc-${id}`} ref={body} hidden={!open} className="px-4 pb-4">
        <div className="grid grid-cols-2 gap-3">{children}</div>
      </div>
    </section>
  );
}
