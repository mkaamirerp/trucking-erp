import { useCallback, useEffect, useState } from "react";
import { emailActionRequired, emailHistory, emailResend, type EmailActionItem, type EmailActionRequired as Data, type EmailHistory } from "../api";

/**
 * Shared "Email Action Required" list. Any module (Payroll, HR, Dispatch, Onboarding...) drops this in with its own `module`.
 * An email stays here, in every state, until it is accepted by the mail server for every required recipient (or a person cancels it).
 * The list is read from the database on every refresh: it does not depend on the browser, the session or the day.
 */
const STATE: Record<string, { label: string; cls: string; help: string }> = {
  queued: { label: "Waiting to send", cls: "border-amber-500/60 text-amber-200", help: "It will be sent in a moment." },
  sending: { label: "Sending", cls: "border-amber-500/60 text-amber-200", help: "The mail server is receiving it now." },
  deferred: { label: "Will retry", cls: "border-amber-500/60 text-amber-200", help: "The mail server asked us to try again later; it retries automatically." },
  partial: { label: "Some recipients failed", cls: "border-red-500/60 text-red-300", help: "Some people received it, others did not. Resend sends only to those who did not." },
  rejected: { label: "Not delivered", cls: "border-red-500/60 text-red-300", help: "The mail server refused every recipient." },
  exhausted: { label: "Gave up", cls: "border-red-500/60 text-red-300", help: "It could not be sent after several tries." },
  blocked: { label: "Cannot send", cls: "border-red-500/60 text-red-300", help: "The company mailbox needs attention in Company Email settings." },
  uncertain: { label: "Unknown result", cls: "border-red-500/60 text-red-300", help: "The system cannot tell whether it was delivered. Check, then Resend if needed." },
  accepted: { label: "Sent", cls: "border-emerald-500/60 text-emerald-300", help: "" },
};
const REASON: Record<string, string> = {
  auth_failed: "The mailbox login was refused. Update the password in Company Email settings.",
  connect_failed: "Could not reach the mail server.",
  sender_changed: "The company mailbox sender address changed after this was queued.",
  no_mailbox: "No company mailbox is set up for this module.",
  no_active_config: "The company mailbox has no working connection.",
  mailbox_not_active: "The company mailbox is not active.",
  tenant_paused: "Company email is paused.",
  credential_unavailable: "The mailbox password could not be read.",
  data_rejected: "The mail server rejected the message.",
  data_temp_fail: "The mail server is busy; it will retry.",
  all_recipients_refused: "The mail server refused every recipient address.",
  recipient_deferred: "The recipient's mail server asked us to retry.",
  no_final_reply: "The mail server never confirmed receipt.",
  max_attempts: "Retry limit reached.",
};

function message(err: unknown): string {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try {
    const d = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof d === "string") return d;
  } catch { /* not JSON */ }
  return raw;
}

function Row({ item, onChanged }: { item: EmailActionItem; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [hist, setHist] = useState<EmailHistory | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const s = STATE[item.state] ?? { label: item.state, cls: "border-[var(--trk-border)] text-[var(--trk-text-muted)]", help: "" };
  const why = item.state_reason ?? item.last_error;
  const canResend = ["partial", "rejected", "exhausted", "blocked", "uncertain", "accepted"].includes(item.state);
  const resend = async (scope: "all" | "failed_only") => {
    setBusy(true); setError(null);
    try { await emailResend(item.id, scope === "failed_only" ? "Resend to recipients who did not receive it" : "Resend from Action Required", scope); onChanged(); }
    catch (e) { setError(message(e)); } finally { setBusy(false); }
  };
  const toggle = async () => {
    setOpen(!open);
    if (!open && !hist) { try { setHist(await emailHistory(item.id)); } catch (e) { setError(message(e)); } }
  };
  return (
    <li className="rounded-lg border border-[var(--trk-border)] p-3" data-testid={`email-item-${item.id}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full border px-2 py-0.5 text-xs ${s.cls}`}>{s.label}</span>
        <span className="text-sm font-medium text-[var(--trk-text)]">{item.template_key.replace(/_/g, " ")}</span>
        <span className="text-xs text-[var(--trk-text-muted)]">{new Date(item.created_at).toLocaleString()}{item.resend_seq > 0 ? ` · resend ${item.resend_seq}` : ""}</span>
        <span className="ml-auto flex gap-2">
          {item.state === "partial" && <button className="rounded-lg border border-amber-500/70 px-2 py-1 text-xs" disabled={busy} onClick={() => resend("failed_only")}>Resend to those who did not receive it</button>}
          {canResend && item.state !== "partial" && <button className="rounded-lg border border-amber-500/70 px-2 py-1 text-xs" disabled={busy} onClick={() => resend("all")}>Resend</button>}
          <button className="rounded-lg border border-[var(--trk-border)] px-2 py-1 text-xs" onClick={toggle}>{open ? "Hide history" : "History"}</button>
        </span>
      </div>
      <p className="mt-1 text-xs text-[var(--trk-text-muted)]">{s.help}{why ? ` ${REASON[why] ?? why}` : ""}</p>
      <ul className="mt-1 text-xs text-[var(--trk-text)]">
        {(item.recipients ?? []).map((r) => (
          <li key={`${r.kind}${r.address}`}>{r.address} — {r.outcome === "accepted" ? "received by mail server" : r.outcome === "rejected" ? "refused" : r.outcome === "deferred" ? "will retry" : r.outcome === "unknown" ? "unknown" : "waiting"}{r.required ? "" : " (optional)"}</li>
        ))}
      </ul>
      {error && <p role="alert" className="mt-1 text-xs text-red-300">{error}</p>}
      {open && hist && (
        <ol className="mt-2 space-y-1 border-t border-[var(--trk-border)] pt-2 text-xs text-[var(--trk-text-muted)]">
          {hist.requests.map((r) => (
            <li key={r.id}>#{r.resend_seq} {STATE[r.state]?.label ?? r.state} · {new Date(r.created_at).toLocaleString()} · from {r.sender_address}
              {r.attempts.map((a) => <div key={String(a.attempt_no)} className="ml-3">attempt {String(a.attempt_no)}: {String(a.outcome ?? "in progress")}{a.error_class ? ` (${String(a.error_class)})` : ""} via {String(a.host)}:{String(a.port)}</div>)}
            </li>
          ))}
        </ol>
      )}
    </li>
  );
}

export default function EmailActionRequired({ module, title = "Email needing action" }: { module?: string; title?: string }) {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setData(await emailActionRequired(module)); setError(null); } catch (e) { setError(message(e)); }
  }, [module]);
  useEffect(() => {
    void load();
    const t = window.setInterval(() => void load(), 15000);
    return () => window.clearInterval(t);
  }, [load]);
  if (error) return <p role="alert" className="text-sm text-red-300">{error}</p>;
  if (!data) return <p className="text-sm text-[var(--trk-text-muted)]">Loading…</p>;
  return (
    <section aria-label={title} className="space-y-2">
      <h3 className="text-sm font-semibold text-[var(--trk-text)]">{title} <span className="text-[var(--trk-text-muted)]">({data.counts.total ?? 0})</span></h3>
      {data.items.length === 0 && data.reported_not_received.length === 0 && <p className="text-sm text-[var(--trk-text-muted)]">Nothing needs attention. Every required email was accepted by the mail server.</p>}
      <ul className="space-y-2">{data.items.map((i) => <Row key={i.id} item={i} onChanged={load} />)}</ul>
      {data.reported_not_received.length > 0 && (
        <>
          <h4 className="pt-2 text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">Reported not received</h4>
          <ul className="space-y-2">{data.reported_not_received.map((i) => <Row key={i.id} item={i} onChanged={load} />)}</ul>
        </>
      )}
    </section>
  );
}
