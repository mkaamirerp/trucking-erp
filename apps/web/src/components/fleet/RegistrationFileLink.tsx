import { useEffect, useState } from "react";
import { getSavedRegistrationDocument, openSavedRegistrationFile, type RegistrationKind, type SavedRegistrationDocument } from "../../api";
import { FORM_LABEL_CLS } from "./FormField";

/** "Registration" line on the Edit panel: View / download link when a registration file is saved, nothing otherwise. */
export default function RegistrationFileLink({ kind, id }: { kind: RegistrationKind; id: number }) {
  const [doc, setDoc] = useState<SavedRegistrationDocument | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let alive = true;
    getSavedRegistrationDocument(kind, id)
      .then((d) => alive && setDoc(d ?? null))
      .catch(() => alive && setDoc(null));
    return () => {
      alive = false;
    };
  }, [kind, id]);
  if (!doc) return null;
  return (
    <div className="col-span-2" data-testid="registration-file">
      <label className={FORM_LABEL_CLS}>Registration</label>
      <button
        type="button"
        onClick={() => {
          setFailed(false);
          openSavedRegistrationFile(kind, id).catch(() => setFailed(true));
        }}
        className="text-sm underline text-[var(--trk-heading)]"
      >
        View / download
      </button>
      {failed && <p className="mt-1 text-xs text-red-500">The registration file could not be opened.</p>}
    </div>
  );
}
