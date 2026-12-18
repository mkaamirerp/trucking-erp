import { REGISTRATION_NOTICE } from "../../lib/fleetForm";

/** Bar above the form: "Upload registration" button, and after a fill the check-everything notice. */
export default function RegistrationNotice({
  what,
  onOpen,
  info,
  title,
}: {
  title?: string;
  what: "truck" | "trailer";
  onOpen: () => void;
  info: { filled: string[]; unclear: string[]; check?: string[] } | null;
}) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-3 rounded border border-[var(--trk-border)] px-4 py-3">
        <div>
          {title && <b className="block text-base text-[var(--trk-text)]">{title}</b>}
          <span className="text-sm text-[var(--trk-text-muted)]">Have the registration? We can fill in the {what} from it.{title ? <> Fields marked <span className="text-[var(--trk-heading)]">*</span> are required.</> : null}</span>
        </div>
        <button
          type="button"
          onClick={onOpen}
          className="shrink-0 px-3 py-1.5 rounded bg-[var(--trk-heading)] text-[var(--trk-bg)] text-sm font-medium"
        >
          Upload registration
        </button>
      </div>
      {info && (
        <div className="rounded border border-amber-500/50 bg-amber-500/10 px-4 py-3 text-sm text-[var(--trk-text)]" role="status" data-testid="registration-notice">
          <p>{REGISTRATION_NOTICE(what)}</p>
          {info.filled.length > 0 && <p className="mt-1 text-xs text-[var(--trk-text-muted)]">Filled: {info.filled.join(", ")}.</p>}
          {info.check && info.check.length > 0 && <p className="mt-1 text-xs text-[var(--trk-text-muted)]">Marked &quot;Please check&quot; (read, but not completely sure): {info.check.join(", ")}.</p>}
          {info.unclear.length > 0 && <p className="mt-1 text-xs text-[var(--trk-text-muted)]">Not read clearly (left blank): {info.unclear.join(", ")}.</p>}
        </div>
      )}
    </div>
  );
}
