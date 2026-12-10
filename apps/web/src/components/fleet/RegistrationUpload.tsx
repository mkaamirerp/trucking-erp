import { useEffect, useRef, useState } from "react";
import { readRegistration, type RegistrationKind, type RegistrationReadResult } from "../../api";

const STEPS = ["Reading your registration…", "Checking the VIN…", "Filling in your details…"] as const;
const ACCEPT = ".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp";

/** "Start with your registration": upload box with progress; never blocks the manual form. */
export default function RegistrationUpload({
  kind,
  open,
  onClose,
  onResult,
}: {
  kind: RegistrationKind;
  open: boolean;
  onClose: () => void;
  onResult: (result: RegistrationReadResult, file: File) => void;
}) {
  const what = kind === "trucks" ? "truck" : "trailer";
  const [step, setStep] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);
  if (!open) return null;

  const busy = step !== null;

  async function onFile(file: File | undefined) {
    if (!file) return;
    setMessage(null);
    setStep(0);
    timer.current = window.setTimeout(() => setStep((s) => (s === 0 ? 1 : s)), 4000);
    try {
      const result = await readRegistration(kind, file);
      window.clearTimeout(timer.current);
      if (result.status !== "ok") {
        setStep(null);
        setMessage(result.message ?? "We couldn't read the registration. Please fill in the form by hand.");
        return;
      }
      setStep(2);
      onResult(result, file);
      window.setTimeout(() => {
        setStep(null);
        onClose();
      }, 700);
    } catch (err) {
      window.clearTimeout(timer.current);
      setStep(null);
      let text = "We couldn't read the registration. Please fill in the form by hand.";
      try {
        const detail = JSON.parse(err instanceof Error ? err.message : "").detail;
        if (typeof detail === "string") text = detail;
      } catch {
        /* keep the plain message */
      }
      setMessage(text);
    } finally {
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 px-4" role="dialog" aria-modal="true" aria-label="Start with your registration">
      <div className="w-full max-w-md rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] p-6 shadow-xl">
        <h3 className="text-lg font-semibold text-[var(--trk-text)]">Start with your registration</h3>
        <p className="mt-2 text-sm text-[var(--trk-text-muted)]">
          Upload it and we&apos;ll fill in the {what} for you. It only takes a few seconds.
        </p>
        {busy && (
          <ol className="mt-4 space-y-1 text-sm" aria-live="polite" data-testid="registration-progress">
            {STEPS.map((label, i) => (
              <li key={label} className={i === step ? "font-medium text-[var(--trk-text)]" : i < (step ?? 0) ? "text-[var(--trk-text-muted)] line-through" : "text-[var(--trk-text-muted)]"}>
                {i === step ? "● " : i < (step ?? 0) ? "✓ " : "○ "}
                {label}
              </li>
            ))}
          </ol>
        )}
        {message && <p className="mt-4 text-sm text-amber-500" role="alert">{message}</p>}
        <input ref={input} type="file" accept={ACCEPT} hidden onChange={(e) => onFile(e.target.files?.[0])} data-testid="registration-file" />
        <div className="mt-6 flex flex-wrap gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={() => input.current?.click()}
            className="px-4 py-2 rounded bg-[var(--trk-heading)] text-[var(--trk-bg)] text-sm font-medium disabled:opacity-50"
          >
            Upload registration
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onClose}
            className="px-4 py-2 rounded border border-[var(--trk-border-strong)] text-[var(--trk-text-muted)] text-sm hover:bg-[var(--trk-border)] disabled:opacity-50"
          >
            I don&apos;t have a registration
          </button>
        </div>
      </div>
    </div>
  );
}
