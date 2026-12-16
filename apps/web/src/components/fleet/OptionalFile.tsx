import { FILE_ACCEPT } from "./DocumentCard";
import { FORM_LABEL_CLS } from "./FormField";

/** Attach a file while adding a unit. It is only kept; nothing is read from it (that is "Start with your registration"). */
export default function OptionalFile({ label, file, onChange }: { label: string; file: File | null; onChange: (f: File | null) => void }) {
  return (
    <div className="col-span-2">
      <label className={FORM_LABEL_CLS}>{label} (optional)</label>
      <input type="file" accept={FILE_ACCEPT} aria-label={label} onChange={(e) => onChange(e.target.files?.[0] ?? null)} className="block text-sm text-[var(--trk-text-muted)]" />
      {file && <p className="mt-1 text-xs text-[var(--trk-text-muted)]">Will be saved with the unit: {file.name}</p>}
    </div>
  );
}
