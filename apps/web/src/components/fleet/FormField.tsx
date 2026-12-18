import { clsx } from "clsx";

export const FORM_INPUT_CLS =
  "w-full rounded border border-[var(--trk-border-strong)] bg-[var(--trk-bg)] px-2.5 py-1.5 text-sm text-[var(--trk-text)] focus:border-[var(--trk-heading)] focus:ring-0 focus:outline-none";
export const FORM_LABEL_CLS = "block text-xs font-medium text-[var(--trk-text-muted)] mb-1";

export const CHECK_CALLOUT = "Please check";

/** One labelled form field. `check` = filled from a medium-confidence registration read (same look as the VIN mark). */
export default function FormField({
  label,
  required,
  error,
  warning,
  callout,
  highlight,
  check,
  plain,
  children,
}: {
  label: string;
  required?: boolean;
  error?: string;
  warning?: string | null;
  callout?: string | null;
  highlight?: boolean;
  check?: boolean;
  /** No grid column classes: the parent lays the field out (unit pages). */
  plain?: boolean;
  children: React.ReactNode;
}) {
  const marked = highlight || !!check;
  const note = callout ?? (check ? CHECK_CALLOUT : null);
  return (
    <div className={clsx(!plain && "col-span-2 sm:col-span-1", marked && "rounded ring-2 ring-amber-500 p-2 -m-2")} data-check={check ? "true" : undefined}>
      <label className={FORM_LABEL_CLS}>
        {label} {required && <span className="text-[var(--trk-heading)]">*</span>}
      </label>
      {children}
      {note && <p className="mt-1 text-xs font-semibold text-amber-500">{note}</p>}
      {error && <p className="mt-1 text-xs text-red-500">{error}</p>}
      {!error && warning && <p className="mt-1 text-xs text-amber-500">Warning: {warning}</p>}
    </div>
  );
}
