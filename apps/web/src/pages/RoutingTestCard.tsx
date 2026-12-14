import { useCallback, useEffect, useRef, useState } from "react";
import { emailRoutingPreview, emailRoutingRecent, emailRoutingSend, emailRoutingStatus, type RoutingPreview, type RoutingTestDetail, type RoutingTestItem } from "../api";

/**
 * Test department routing (owner 2026-12-14). One shared function for HR, Payroll, Dispatch, Accounting, Management and General.
 * The sender shown here comes from the server's one routing engine; the message goes through the normal queue, worker and delivery
 * history. Collapsed by default. "Accepted" means the mail provider accepted it; inbox delivery is never claimed as confirmed.
 */
const TEST_DEPTS: [string, string][] = [["hr", "HR"], ["payroll", "Payroll"], ["dispatch", "Dispatch"], ["accounting", "Accounting"], ["management", "Management"], ["general", "General / Info"]];
const DISMISS_KEY = "ces-routing-test-dismissed";
const EMAIL = /^[^@\s,;<>()]+@[^@\s,;<>()]+\.[A-Za-z]{2,}$/;

function parse(err: unknown): { code?: string; message: string; preview?: RoutingPreview } {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try {
    const d = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof d === "string") return { message: d };
    if (d && typeof d === "object") { const o = d as { code?: string; message?: string; preview?: RoutingPreview }; return { code: o.code, message: o.message ?? raw, preview: o.preview }; }
  } catch { /* plain text */ }
  return { message: raw };
}
const loadDismissed = (): number[] => { try { return JSON.parse(window.localStorage.getItem(DISMISS_KEY) ?? "[]") as number[]; } catch { return []; } };
const at = (iso: string | null) => (iso ? new Date(iso).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }) : "");

export default function RoutingTestCard() {
  const [open, setOpen] = useState(false);
  const [dept, setDept] = useState("hr");
  const [to, setTo] = useState("");
  const [preview, setPreview] = useState<RoutingPreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [changed, setChanged] = useState<{ from: string | null; to: string | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [items, setItems] = useState<RoutingTestItem[]>([]);
  const [dismissed, setDismissed] = useState<number[]>(loadDismissed);
  const [detail, setDetail] = useState<RoutingTestDetail | null>(null);
  const previewRef = useRef<RoutingPreview | null>(null);
  previewRef.current = preview;

  const refreshPreview = useCallback(async (d: string) => {
    try { const p = await emailRoutingPreview(d); setPreview(p); setPreviewError(null); return p; }
    catch (e) { setPreview(null); setPreviewError(parse(e).message); return null; }
  }, []);
  const refreshItems = useCallback(async () => { try { setItems((await emailRoutingRecent()).items); } catch { /* shown on the next poll */ } }, []);

  useEffect(() => { if (open) { setChanged(null); setSendError(null); void refreshPreview(dept); } }, [open, dept, refreshPreview]);
  useEffect(() => { if (open) void refreshItems(); }, [open, refreshItems]);
  const inProgress = items.some((i) => i.in_progress);
  useEffect(() => {                                   // the result moves from Queued to the worker's real outcome by itself
    if (!open || !inProgress) return;
    const t = window.setInterval(() => { void refreshItems(); }, 2000);
    return () => window.clearInterval(t);
  }, [open, inProgress, refreshItems]);

  const recipientOk = EMAIL.test(to.trim());
  const canSend = !!preview?.can_send && recipientOk && !busy;
  const send = async () => {
    if (!preview) return;
    setBusy(true); setSendError(null);
    try {
      await emailRoutingSend({ department: dept, to: to.trim(), expected_fingerprint: preview.fingerprint });
      setChanged(null); await refreshItems();
    } catch (e) {
      const p = parse(e);
      if (p.code === "routing_changed" && p.preview) { setChanged({ from: previewRef.current?.sender ?? null, to: p.preview.sender }); setPreview(p.preview); }
      else { setSendError(p.message); void refreshPreview(dept); }
    } finally { setBusy(false); }
  };
  const dismiss = (id: number) => { const next = [...dismissed, id]; setDismissed(next); window.localStorage.setItem(DISMISS_KEY, JSON.stringify(next)); };
  const showDetail = async (id: number) => { if (detail?.request_id === id) { setDetail(null); return; } try { setDetail(await emailRoutingStatus(id)); } catch { setDetail(null); } };

  const latestAccepted = items.find((i) => i.accepted)?.request_id;
  const visible = items.filter((i) => i.in_progress || (i.failed && !i.resolved && !dismissed.includes(i.request_id)) || (i.accepted && i.request_id === latestAccepted && !dismissed.includes(i.request_id)));
  const failures = items.filter((i) => i.failed && !i.resolved && !dismissed.includes(i.request_id)).length;

  return (
    <section className="ces-card" aria-labelledby="ces-rth" data-testid="routing-test-card">
      <button className="ces-sec" type="button" aria-expanded={open} aria-controls="ces-rtbody" onClick={() => setOpen((o) => !o)} style={{ width: "100%", textAlign: "left", background: "none", border: 0, padding: 0 }}>
        <div className="ces-ic ces-g"><svg><use href="#ces-send" /></svg></div>
        <div>
          <h2 id="ces-rth">Test department routing <span className="ces-tag">{open ? "Hide" : "Show"}</span>{!open && failures > 0 && <span className="ces-pill ces-bad">{failures} failed</span>}</h2>
          <p>Send one clearly marked test message to check which email account each department really sends from.</p>
        </div>
      </button>
      {open && (
        <div id="ces-rtbody" style={{ marginTop: 14 }}>
          <div className="ces-line ces-d" style={{ gridTemplateColumns: "200px minmax(0,1fr)" }}>
            <label className="ces-field"><span className="ces-sr">Department</span>
              <select aria-label="Department" value={dept} onChange={(e) => setDept(e.target.value)}>{TEST_DEPTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
            </label>
            <div data-testid="rt-sender" aria-live="polite" style={{ alignSelf: "center" }}>
              {previewError ? <span className="ces-note ces-bad">{previewError}</span> : !preview ? <span className="ces-spin" /> : (
                <>
                  <b>Will send from</b>{" "}
                  {preview.sender ? <span>{preview.sender} <span className="ces-pill ces-ok">Can send</span></span> : <span className="ces-pill ces-bad">Cannot send</span>}
                  <div className="ces-under"><span>{preview.reason}</span></div>
                </>
              )}
            </div>
          </div>
          <div className="ces-line ces-m" style={{ marginTop: 10, gridTemplateColumns: "minmax(0,1fr) auto" }}>
            <label className="ces-field"><span className="ces-sr">Send test to</span>
              <input aria-label="Send test to" type="email" inputMode="email" autoComplete="off" placeholder="name@example.com" value={to} onChange={(e) => setTo(e.target.value)} /></label>
            <button className="ces-btn ces-pri" type="button" disabled={!canSend} onClick={send}>{busy ? (<><span className="ces-spin" />Sending</>) : changed ? "Confirm and send" : "Send routing test"}</button>
          </div>
          {changed && <p className="ces-note ces-bad" role="alert">The sending account for this department changed since you looked: it was {changed.from ?? "unavailable"} and is now {changed.to ?? "unavailable"}. Check the sender above, then confirm to send.</p>}
          {sendError && <p className="ces-note ces-bad" role="alert">{sendError}</p>}
          <p className="ces-note" style={{ marginTop: 8 }}>The message is marked as a routing test, goes through the normal email queue and delivery history, and creates no business records. Limit: 10 per minute and 30 per hour per company.</p>

          {visible.length > 0 && (
            <div className="ces-rows" style={{ marginTop: 14 }} data-testid="rt-results">
              {visible.map((i) => (
                <div className="ces-rowi" key={i.request_id} data-testid={`rt-${i.request_id}`}>
                  <span className="ces-dn"><span className="ces-chip">{i.department_label}</span></span>
                  <span className="ces-em">{i.sender ?? "(no sender)"} → {i.to}<small>{at(i.created_at)}{i.attempts ? ` · ${i.attempts} attempt${i.attempts === 1 ? "" : "s"}` : ""}</small></span>
                  <span className={`ces-pill ${i.accepted ? "ces-ok" : i.failed ? "ces-bad" : "ces-off"}`}>{i.in_progress && <span className="ces-spin" />}{i.state_label}</span>
                  <span className="ces-acts">
                    <button className="ces-btn ces-sm" type="button" onClick={() => showDetail(i.request_id)}>Delivery history</button>
                    {(i.failed || i.accepted) && <button className="ces-btn ces-sm ces-ghost" type="button" onClick={() => dismiss(i.request_id)}>Dismiss</button>}
                  </span>
                  {i.accepted && <span className="ces-note ces-off">The mail provider accepted this message. TruckERP can't confirm it reached the inbox: check the recipient's inbox.</span>}
                  {i.failed && <span className="ces-note ces-bad">{i.state_label}{i.error ? ` (${i.error})` : i.reason ? ` (${i.reason})` : ""}. This stays here until you dismiss it or a later test for {i.department_label} is accepted.</span>}
                  {detail?.request_id === i.request_id && (
                    <span className="ces-note" data-testid="rt-detail">{detail.history.requests.flatMap((r) => r.attempts).map((a) => `Attempt ${a.attempt_no}: ${a.outcome ?? "in progress"}${a.error_class ? `, ${a.error_class}` : ""}${a.provider_code ? ` (${a.provider_code})` : ""} from ${a.sender_address}`).join(" · ") || "No attempt has started yet."}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
