import { useRef, useState } from "react";
import { clsx } from "clsx";
import { emailFleetFile, getFleetFile, uploadFleetFile, type FleetFileType, type RegistrationKind } from "../../api";
import { FILE_ACCEPT } from "./DocumentCard";
import { errorText } from "./errorText";
import { Sec } from "./UnitPageParts";
import { expiryStatus } from "../../lib/fleetExpiry";
import { FORM_INPUT_CLS } from "./FormField";
import { STARTING_PERMIT_TYPES } from "../../lib/fleetForm";

/** One line of the Permits & Compliance card while editing. `id` is missing until the row is saved on the server. */
export type PermitDraft = { key: string; id?: number; type: string; expiry: string; hasFile: boolean; file: File | null; starting: boolean };

let seq = 0;
export const newPermitKey = () => `p${++seq}`;

const CHIP: Record<string, string> = {
  red: "bg-red-500/20 text-red-300",
  amber: "bg-amber-500/20 text-amber-300",
  grey: "bg-[var(--trk-surface-2,var(--trk-border))] text-[var(--trk-text-muted)]",
  ok: "bg-emerald-500/15 text-emerald-300",
};

const Clip = ({ filled = false }: { filled?: boolean }) => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={filled ? 3 : 2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 12.5l-8.5 8.5a5 5 0 0 1-7-7l9-9a3.5 3.5 0 0 1 5 5l-9 9a2 2 0 0 1-3-3l8-8" />
  </svg>
);

/** The row's file control: empty clip uploads; filled clip opens View/Download, Email to…, Replace (same routes as Registration/Insurance). */
function PermitClip({ kind, unitId, row, onChange }: { kind: RegistrationKind; unitId?: number; row: PermitDraft; onChange: (p: Partial<PermitDraft>) => void }) {
  const [menu, setMenu] = useState(false);
  const [to, setTo] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ bad: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const saved = !!(row.id && unitId);
  const has = row.hasFile || !!row.file;
  const type: FleetFileType | null = saved ? (`permit_${row.id as number}` as FleetFileType) : null;

  const pick = async (f: File | undefined) => {
    if (!f) return;
    setMsg(null); setMenu(false);
    if (!type) { onChange({ file: f }); return; }
    setBusy(true);
    try { await uploadFleetFile(kind, unitId!, type, f); onChange({ hasFile: true }); }
    catch (e) { setMsg({ bad: true, text: errorText(e, "Could not upload the file.") }); }
    finally { setBusy(false); if (input.current) input.current.value = ""; }
  };
  const view = async (download: boolean) => {
    setMsg(null);
    try {
      const blob = type ? await getFleetFile(kind, unitId!, type) : row.file!;
      const url = URL.createObjectURL(blob);
      if (download) { const a = document.createElement("a"); a.href = url; a.download = `${row.type}.${blob.type === "application/pdf" ? "pdf" : "jpg"}`; a.click(); }
      else window.open(url, "_blank", "noopener");
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch { setMsg({ bad: true, text: "The file could not be opened." }); }
    setMenu(false);
  };
  const send = async () => {
    setBusy(true); setMsg(null);
    try { await emailFleetFile(kind, unitId!, type!, (to ?? "").trim(), ""); setMsg({ bad: false, text: `Queued to send to ${(to ?? "").trim()}.` }); setTo(null); setMenu(false); }
    catch (e) { setMsg({ bad: true, text: errorText(e, "Could not send the email.") }); }
    finally { setBusy(false); }
  };
  const item = "block w-full px-3 py-1.5 text-left text-xs text-[var(--trk-text)] hover:bg-[var(--trk-border)] disabled:opacity-50";
  return (
    <div className="relative">
      <input ref={input} type="file" accept={FILE_ACCEPT} hidden aria-label={`${row.type} file`} onChange={(e) => void pick(e.target.files?.[0])} />
      <button type="button" disabled={busy} aria-label={`${row.type} file`} aria-haspopup={has ? "menu" : undefined} aria-expanded={has ? menu : undefined}
        title={has ? "File attached: View, Email, Replace" : "No file: click to upload"}
        onClick={() => (has ? setMenu((m) => !m) : input.current?.click())}
        className={clsx("flex h-7 w-7 items-center justify-center rounded border disabled:opacity-50", has ? "border-emerald-500/60 bg-emerald-500/20 text-emerald-300" : "border-[var(--trk-border-strong)] text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]")}>
        <Clip filled={has} />
      </button>
      {menu && has && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-40 overflow-hidden rounded border border-[var(--trk-border-strong)] bg-[var(--trk-bg)] shadow-lg">
          <button type="button" role="menuitem" className={item} onClick={() => void view(false)}>View</button>
          <button type="button" role="menuitem" className={item} onClick={() => void view(true)}>Download</button>
          <button type="button" role="menuitem" className={item} disabled={!saved} title={saved ? undefined : "Save the page first"} onClick={() => { setTo(""); setMenu(false); }}>Email to…</button>
          <button type="button" role="menuitem" className={item} onClick={() => input.current?.click()}>Replace</button>
        </div>
      )}
      {to !== null && (
        <div className="absolute right-0 z-20 mt-1 flex w-64 gap-1 rounded border border-[var(--trk-border-strong)] bg-[var(--trk-bg)] p-2 shadow-lg">
          <input type="email" autoFocus value={to} onChange={(e) => setTo(e.target.value)} placeholder="name@company.com" aria-label="Email address" className={`${FORM_INPUT_CLS} !py-1 text-xs`}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void send(); } if (e.key === "Escape") setTo(null); }} />
          <button type="button" disabled={busy || !to.includes("@")} onClick={() => void send()} className="rounded border border-[var(--trk-border-strong)] px-2 text-xs disabled:opacity-50">Send</button>
        </div>
      )}
      {msg && <p role="status" className={clsx("absolute right-0 z-20 mt-1 w-56 rounded bg-[var(--trk-bg)] p-1 text-xs", msg.bad ? "text-red-400" : "text-emerald-400")}>{msg.text}</p>}
    </div>
  );
}

/**
 * Permits & Compliance: document type, expiry date and file per row (owner 2026-12-18). Dates are part of the page form (saved with
 * its Save button). A saved row's file uses the same DocumentCard as Registration and Insurance; a row that is not saved yet
 * (new unit, or a document type just added) keeps the chosen file until the page is saved.
 */
export default function PermitsCard({ kind, unitId, rows, onRows }: { kind: RegistrationKind; unitId?: number; rows: PermitDraft[]; onRows: (r: PermitDraft[]) => void }) {
  const [adding, setAdding] = useState<string | null>(null);
  const [addError, setAddError] = useState<string | null>(null);
  const suggestions = [...STARTING_PERMIT_TYPES.trucks, "Oversize permit", "Fuel tax decal", "Weight permit"];
  const patch = (key: string, p: Partial<PermitDraft>) => onRows(rows.map((r) => (r.key === key ? { ...r, ...p } : r)));

  const add = () => {
    const name = (adding ?? "").replace(/\s+/g, " ").trim();
    if (!name) return;
    if (rows.some((r) => r.type.toLowerCase() === name.toLowerCase())) { setAddError(`${name} is already listed.`); return; }
    onRows([...rows, { key: newPermitKey(), type: name, expiry: "", hasFile: false, file: null, starting: false }]);
    setAdding(null); setAddError(null);
  };

  return (
    <Sec title="Permits & Compliance">
      <div className="flex flex-col">
        {rows.map((r) => {
          const s = expiryStatus(r.expiry);
          return (
            <div key={r.key} className="border-b border-[var(--trk-border)] py-1 last:border-b-0" data-testid={`permit-${r.type}`}>
              <div className="grid items-center gap-2" style={{ gridTemplateColumns: "minmax(0,1fr) 128px 74px 28px" }}>
                <span className="truncate text-[13px] text-[var(--trk-text)]" title={r.type}>{r.type}</span>
                <input type="date" value={r.expiry} onChange={(e) => patch(r.key, { expiry: e.target.value })} aria-label={`${r.type} expiry`}
                  className={`${FORM_INPUT_CLS} !py-0.5 !px-1.5 text-[13px]`} />
                <span className={clsx("rounded-full px-2 py-0.5 text-center text-[11px] font-semibold whitespace-nowrap", CHIP[s.level])} data-level={s.level}>{s.chip}</span>
                <PermitClip kind={kind} unitId={unitId} row={r} onChange={(p) => patch(r.key, p)} />
              </div>
              {r.file && !r.id && <p className="mt-0.5 text-[11px] text-[var(--trk-text-muted)]">Saved with the page: {r.file.name}</p>}
            </div>
          );
        })}
      </div>
      {adding === null ? (
        <button type="button" onClick={() => setAdding("")} className="mt-1 rounded border border-[var(--trk-border-strong)] px-2.5 py-1 text-xs text-[var(--trk-text)] hover:bg-[var(--trk-border)]">+ Add document</button>
      ) : (
        <div className="mt-1">
          <div className="flex gap-2">
            <input autoFocus value={adding} maxLength={100} onChange={(e) => { setAdding(e.target.value); setAddError(null); }} placeholder="Pick a type or type a name" list="permit-type-options"
              aria-label="New document type" className={`${FORM_INPUT_CLS} !py-1 text-[13px]`}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } if (e.key === "Escape") { setAdding(null); setAddError(null); } }} />
            <datalist id="permit-type-options">{suggestions.filter((t) => !rows.some((r) => r.type.toLowerCase() === t.toLowerCase())).map((t) => <option key={t} value={t} />)}</datalist>
            <button type="button" onClick={add} className="rounded border border-[var(--trk-border-strong)] px-2.5 text-xs">Add</button>
            <button type="button" onClick={() => { setAdding(null); setAddError(null); }} className="rounded border border-[var(--trk-border-strong)] px-2.5 text-xs text-[var(--trk-text-muted)]">Cancel</button>
          </div>
          {addError && <p role="alert" className="mt-1 text-xs text-red-400">{addError}</p>}
        </div>
      )}
    </Sec>
  );
}
