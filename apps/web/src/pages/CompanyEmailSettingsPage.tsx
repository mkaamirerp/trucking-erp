import { useCallback, useEffect, useState } from "react";
import {
  emailActivateConfig, emailCreateMailbox, emailDiscover, emailNewConfig, emailOverview, emailSetRoute, emailTestEmail,
  type EmailDiscovery, type EmailMailbox, type EmailSettingsOverview,
} from "../api";
import EmailActionRequired from "../components/EmailActionRequired";

const INPUT = "w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-2 text-sm text-[var(--trk-text)]";
const LABEL = "block text-xs font-medium uppercase tracking-wider text-[var(--trk-text-muted)]";
const BUTTON = "rounded-lg border border-amber-500/70 bg-amber-500/15 px-3 py-1.5 text-sm font-semibold text-amber-100 disabled:opacity-50";
const QUIET = "rounded-lg border border-[var(--trk-border)] px-3 py-1.5 text-sm text-[var(--trk-text)] disabled:opacity-50";

const ERR: Record<string, string> = {
  auth_failed: "The mail server refused the login. Check the password (and the login name under Advanced).",
  connect_failed: "Could not connect to the mail server. Check the server name, port and security under Advanced.",
  sender_refused: "The mail server does not allow this sender address for this login.",
  smtp_error: "The mail server answered with an error.",
};

function message(err: unknown): string {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try { const d = (JSON.parse(raw) as { detail?: unknown }).detail; if (typeof d === "string") return d; } catch { /* not JSON */ }
  return raw;
}

function badge(m: EmailMailbox): { text: string; cls: string } {
  if (m.ready && m.health === "failed") return { text: "Needs attention", cls: "border-red-500/60 text-red-300" };
  if (m.ready) return { text: "Ready to send", cls: "border-emerald-500/60 text-emerald-300" };
  if (m.candidate_state === "failed") return { text: "Test failed", cls: "border-red-500/60 text-red-300" };
  if (m.candidate_state === "verified") return { text: "Tested · not active yet", cls: "border-amber-500/60 text-amber-200" };
  return { text: "Not set up", cls: "border-[var(--trk-border)] text-[var(--trk-text-muted)]" };
}

function ConnectForm({ mailbox, onDone, onCancel }: { mailbox: EmailMailbox | null; onDone: () => void; onCancel: () => void }) {
  const [address, setAddress] = useState(mailbox?.email_address ?? "");
  const [name, setName] = useState(mailbox?.display_name ?? "");
  const [password, setPassword] = useState("");
  const [disc, setDisc] = useState<EmailDiscovery | null>(null);
  const [adv, setAdv] = useState(false);
  const [host, setHost] = useState(mailbox?.host ?? "");
  const [port, setPort] = useState(String(mailbox?.port ?? 587));
  const [security, setSecurity] = useState(mailbox?.security ?? "starttls");
  const [username, setUsername] = useState(mailbox?.username ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);

  const find = async () => {
    setError(null);
    try {
      const d = await emailDiscover(address.trim());
      setDisc(d); setHost(d.host); setPort(String(d.port)); setSecurity(d.security);
      if (!username) setUsername(address.trim());
    } catch (e) { setError(message(e)); }
  };
  const connect = async () => {
    setBusy(true); setError(null); setResult(null);
    try {
      const id = mailbox?.id ?? (await emailCreateMailbox(address.trim(), name.trim() || address.trim())).mailbox_id;
      const r = await emailNewConfig(id, { host: host.trim(), port: Number(port), security, username: (username || address).trim(), password, sender_address: address.trim() });
      if (!r.verified) { setError(ERR[r.error_class ?? ""] ?? "The connection test failed."); return; }
      await emailActivateConfig(r.config_id);
      setResult("Connected and ready to send."); setPassword(""); onDone();
    } catch (e) { setError(message(e)); } finally { setBusy(false); }
  };
  const ready = address.includes("@") && password && host && port;
  return (
    <div className="space-y-3 rounded-lg border border-[var(--trk-border)] p-4" aria-label="Connect a company mailbox">
      <div><label className={LABEL} htmlFor="ce-address">Email address</label>
        <input id="ce-address" className={INPUT} value={address} disabled={!!mailbox} onChange={(e) => setAddress(e.target.value)} onBlur={() => address.includes("@") && !disc && find()} placeholder="payroll@yourcompany.com" /></div>
      <div><label className={LABEL} htmlFor="ce-name">Name shown to recipients</label>
        <input id="ce-name" className={INPUT} value={name} onChange={(e) => setName(e.target.value)} placeholder="Your Company Payroll" /></div>
      {disc && <p className="text-sm text-[var(--trk-text-muted)]" data-testid="discovery">Detected: <strong>{disc.provider}</strong>. {disc.hint}</p>}
      <div><label className={LABEL} htmlFor="ce-password">Mailbox password</label>
        <input id="ce-password" type="password" autoComplete="new-password" className={INPUT} value={password} onChange={(e) => setPassword(e.target.value)} /></div>
      <button type="button" className="text-xs underline text-[var(--trk-text-muted)]" onClick={() => setAdv(!adv)}>{adv ? "Hide advanced" : "Advanced"}</button>
      {adv && (
        <div className="grid grid-cols-2 gap-3">
          <div><label className={LABEL} htmlFor="ce-host">Server</label><input id="ce-host" className={INPUT} value={host} onChange={(e) => setHost(e.target.value)} /></div>
          <div><label className={LABEL} htmlFor="ce-port">Port</label><input id="ce-port" className={INPUT} value={port} onChange={(e) => setPort(e.target.value)} /></div>
          <div><label className={LABEL} htmlFor="ce-sec">Security</label>
            <select id="ce-sec" className={INPUT} value={security} onChange={(e) => setSecurity(e.target.value)}><option value="starttls">STARTTLS</option><option value="tls">SSL/TLS</option></select></div>
          <div><label className={LABEL} htmlFor="ce-user">Login name</label><input id="ce-user" className={INPUT} value={username} onChange={(e) => setUsername(e.target.value)} /></div>
        </div>
      )}
      {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
      {result && <p role="status" className="text-sm text-emerald-300">{result}</p>}
      <div className="flex gap-2">
        <button className={BUTTON} disabled={busy || !ready} onClick={connect}>{busy ? "Testing…" : "Test and connect"}</button>
        <button className={QUIET} onClick={onCancel}>Close</button>
      </div>
    </div>
  );
}

export default function CompanyEmailSettingsPage() {
  const [data, setData] = useState<EmailSettingsOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<EmailMailbox | "new" | null>(null);
  const [testTo, setTestTo] = useState<Record<number, string>>({});
  const [note, setNote] = useState<string | null>(null);
  const load = useCallback(async () => { try { setData(await emailOverview()); setError(null); } catch (e) { setError(message(e)); } }, []);
  useEffect(() => { void load(); }, [load]);

  const route = async (module: string, v: string) => {
    try { await emailSetRoute(module, v ? Number(v) : null); await load(); } catch (e) { setError(message(e)); }
  };
  const sendTest = async (m: EmailMailbox) => {
    setNote(null);
    try { await emailTestEmail(m.id, testTo[m.id] ?? ""); setNote(`Test email queued from ${m.email_address}. Watch "Email needing action" below.`); } catch (e) { setError(message(e)); }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6">
      <header>
        <h1 className="text-xl font-semibold text-[var(--trk-text)]">Company Email</h1>
        <p className="text-sm text-[var(--trk-text-muted)]">The mailboxes your company sends from. TruckERP sends payroll, onboarding, HR and dispatch messages through them.</p>
      </header>
      {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
      {note && <p role="status" className="text-sm text-emerald-300">{note}</p>}
      <section className="space-y-3">
        <div className="flex items-center justify-between"><h2 className="text-sm font-semibold text-[var(--trk-text)]">Mailboxes</h2>
          <button className={BUTTON} onClick={() => setForm("new")}>Add mailbox</button></div>
        {form && <ConnectForm mailbox={form === "new" ? null : form} onDone={() => void load()} onCancel={() => setForm(null)} />}
        {data && data.mailboxes.length === 0 && !form && <p className="text-sm text-[var(--trk-text-muted)]">No mailbox yet. Add the address your company sends from.</p>}
        <ul className="space-y-2">
          {data?.mailboxes.map((m) => { const b = badge(m); return (
            <li key={m.id} className="rounded-lg border border-[var(--trk-border)] p-3" data-testid={`mailbox-${m.id}`}>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium text-[var(--trk-text)]">{m.email_address}</span>
                {m.is_master && <span className="text-xs text-[var(--trk-text-muted)]">main mailbox</span>}
                <span className={`rounded-full border px-2 py-0.5 text-xs ${b.cls}`}>{b.text}</span>
                <button className={`${QUIET} ml-auto`} onClick={() => setForm(m)}>{m.ready ? "Change connection" : "Connect"}</button>
              </div>
              {m.last_error_class && m.health === "failed" && <p className="mt-1 text-xs text-red-300">{ERR[m.last_error_class] ?? m.last_error_class}</p>}
              {m.ready && (
                <div className="mt-2 flex gap-2">
                  <input aria-label={`Send a test email from ${m.email_address} to`} className={INPUT} placeholder="send a test email to…" value={testTo[m.id] ?? ""} onChange={(e) => setTestTo({ ...testTo, [m.id]: e.target.value })} />
                  <button className={QUIET} disabled={!(testTo[m.id] ?? "").includes("@")} onClick={() => sendTest(m)}>Send test</button>
                </div>
              )}
            </li>); })}
        </ul>
      </section>
      {data && data.mailboxes.some((m) => m.ready) && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold text-[var(--trk-text)]">Which mailbox sends what</h2>
          <p className="text-xs text-[var(--trk-text-muted)]">Anything not assigned uses the main mailbox.</p>
          {data.modules.map((mod) => (
            <div key={mod.code} className="flex items-center gap-3"><label className="w-32 text-sm text-[var(--trk-text)]" htmlFor={`route-${mod.code}`}>{mod.label}</label>
              <select id={`route-${mod.code}`} className={INPUT} value={data.routes[mod.code] ?? ""} onChange={(e) => route(mod.code, e.target.value)}>
                <option value="">Main mailbox</option>
                {data.mailboxes.filter((m) => m.ready).map((m) => <option key={m.id} value={m.id}>{m.email_address}</option>)}
              </select></div>
          ))}
        </section>
      )}
      <EmailActionRequired title="Email needing action" />
    </div>
  );
}
