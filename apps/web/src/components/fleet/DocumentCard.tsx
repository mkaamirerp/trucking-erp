import { useCallback, useEffect, useRef, useState } from "react";
import { emailFleetFile, getFleetFile, getFleetFileInfo, uploadFleetFile, type FleetFileType, type RegistrationKind, type SavedRegistrationDocument } from "../../api";
import { FORM_INPUT_CLS } from "./FormField";
import { errorText } from "./errorText";

export const FILE_ACCEPT = ".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp";
const LABEL: Record<string, string> = { registration: "Registration", insurance: "Insurance" };

/** Saved registration / insurance file: small picture, open, download, email, replace (owner 2026-12-16). */
export default function DocumentCard({ kind, id, type, compact = false, label: labelProp, onHasFile }: { kind: RegistrationKind; id: number; type: FleetFileType; compact?: boolean; label?: string; onHasFile?: (has: boolean) => void }) {
  const [doc, setDoc] = useState<SavedRegistrationDocument | null>(null);
  const [preview, setPreview] = useState<{ url: string; pdf: boolean } | null>(null);
  const [to, setTo] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ bad: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const label = labelProp ?? LABEL[type] ?? type;

  const load = useCallback(() => {
    getFleetFileInfo(kind, id, type).then((d) => { setDoc(d ?? null); onHasFile?.(!!d); }).catch(() => setDoc(null));
  }, [kind, id, type]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(load, [load]);

  useEffect(() => {
    if (!doc) return;
    let alive = true;
    let url = "";
    getFleetFile(kind, id, type)
      .then((blob) => {
        if (!alive) return;
        url = URL.createObjectURL(blob);
        setPreview({ url, pdf: blob.type === "application/pdf" });
      })
      .catch(() => alive && setMsg({ bad: true, text: "The file could not be opened." }));
    return () => {
      alive = false;
      setPreview(null);
      if (url) URL.revokeObjectURL(url);
    };
  }, [doc, kind, id, type]);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setBusy(true); setMsg(null);
    try {
      await uploadFleetFile(kind, id, type, file);
      load();
    } catch (e) {
      setMsg({ bad: true, text: errorText(e, "Could not upload the file.") });
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };
  const send = async () => {
    setBusy(true); setMsg(null);
    try {
      await emailFleetFile(kind, id, type, (to ?? "").trim(), "");
      setMsg({ bad: false, text: `Queued to send to ${(to ?? "").trim()}.` });
      setTo(null);
    } catch (e) {
      setMsg({ bad: true, text: errorText(e, "Could not send the email.") });
    } finally {
      setBusy(false);
    }
  };
  const btn = "rounded border border-[var(--trk-border-strong)] px-2 py-1 text-xs disabled:opacity-50";
  const ext = preview?.pdf ? "pdf" : "jpg";

  const thumb = (
    <a href={preview?.url} target="_blank" rel="noreferrer" title={`Open the ${type}`}
      className={`relative block overflow-hidden rounded border border-[var(--trk-border)] bg-white ${compact ? "h-11 w-16 shrink-0" : "h-36"}`}>
      {preview && !preview.pdf ? <img src={preview.url} alt={`${label} preview`} className="h-full w-full object-contain" /> : null}
      {preview?.pdf ? <iframe src={`${preview.url}#toolbar=0&navpanes=0&view=FitH`} title={`${label} preview`} tabIndex={-1} className="pointer-events-none h-full w-full" /> : null}
      {!preview ? <span className="block p-3 text-xs text-gray-500">Loading…</span> : null}
    </a>
  );
  const actions = (
    <div className={`flex flex-wrap gap-2 ${compact ? "" : "mt-2"}`}>
      <a className={btn} href={preview?.url} download={`${type}.${ext}`}>Download</a>
      <button type="button" className={btn} onClick={() => setTo(to === null ? "" : null)}>Email to…</button>
      <button type="button" className={btn} disabled={busy} onClick={() => input.current?.click()}>Replace</button>
    </div>
  );
  const emailRow = to !== null && (
    <div className="mt-2 flex gap-2">
      <input type="email" value={to} onChange={(e) => setTo(e.target.value)} placeholder="name@company.com" aria-label="Email address" className={FORM_INPUT_CLS}
        onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void send(); } }} />
      <button type="button" className={btn} disabled={busy || !to.includes("@")} onClick={() => void send()}>Send</button>
    </div>
  );
  const uploadBtn = <button type="button" className={btn} disabled={busy} onClick={() => input.current?.click()}>{busy ? "Uploading…" : `Upload ${type}`}</button>;
  const fileInput = <input ref={input} type="file" accept={FILE_ACCEPT} hidden onChange={(e) => void upload(e.target.files?.[0])} aria-label={`${label} file`} />;
  const message = msg && <p role="status" className={`mt-2 text-xs ${msg.bad ? "text-red-500" : "text-emerald-400"}`}>{msg.text}</p>;

  if (compact) {
    // Unit pages (owner 2026-12-18): a small thumbnail with the label and buttons beside it.
    return (
      <div className="border-t border-[var(--trk-border)] pt-2" data-testid={`file-${type}`}>
        {fileInput}
        <div className="flex flex-wrap items-center gap-2.5">
          {doc && thumb}
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <span className="text-xs text-[var(--trk-text-muted)]">{label} file</span>
            {doc ? actions : <div>{uploadBtn}</div>}
          </div>
        </div>
        {doc && emailRow}
        {message}
      </div>
    );
  }

  return (
    <div className="rounded border border-[var(--trk-border)] p-3" data-testid={`file-${type}`}>
      <div className="mb-2 text-xs font-semibold text-[var(--trk-text-muted)]">{label} file</div>
      {fileInput}
      {doc ? <>{thumb}{actions}{emailRow}</> : uploadBtn}
      {message}
    </div>
  );
}
