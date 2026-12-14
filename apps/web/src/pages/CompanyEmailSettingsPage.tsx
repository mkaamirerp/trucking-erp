import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import {
  emailCreateAccount, emailDelete, emailDisable, emailDiscover, emailEditAccount, emailEnable, emailOAuthStart, emailOverview, emailTestAccount,
  type EmailAccount, type EmailSettingsOverview,
} from "../api";
import RoutingTestCard from "./RoutingTestCard";
import "../styles/company-email-settings.css";

/**
 * Company Email Settings, built exactly as the owner-approved page docs/email/company_email_settings.html (2026-12-13).
 * Master Company Email (optional) and Department Accounts (optional, one line: departments + email + password + Create).
 * The same component is a step of company setup at signup (`CompanyEmailSettingsPanel` with `onSkip`).
 * Passwords are write-only: they are sent once and never come back.
 */

const DEPTS: [string, string][] = [["hr", "HR"], ["payroll", "Payroll"], ["dispatch", "Dispatch"], ["accounting", "Accounting"], ["onboarding", "Onboarding"], ["management", "Management"], ["general", "General / Info"]];
const DN: Record<string, string> = Object.fromEntries(DEPTS);
const EX: Record<string, string> = { hr: "hr@yourcompany.com", payroll: "payroll@yourcompany.com", dispatch: "dispatch@yourcompany.com", accounting: "accounting@yourcompany.com", onboarding: "careers@yourcompany.com", management: "office@yourcompany.com", general: "info@yourcompany.com" };
type Preset = { label: string; host: string; port: string; sec: string };
const PRESET: Record<string, Preset> = {
  google: { label: "Gmail / Google Workspace", host: "smtp.gmail.com", port: "587", sec: "STARTTLS" },
  microsoft: { label: "Microsoft 365 / Outlook", host: "smtp.office365.com", port: "587", sec: "STARTTLS" },
  ionos: { label: "IONOS", host: "smtp.ionos.com", port: "587", sec: "STARTTLS" },
  godaddy: { label: "GoDaddy", host: "smtpout.secureserver.net", port: "465", sec: "SSL/TLS" },
  zoho: { label: "Zoho Mail", host: "smtp.zoho.com", port: "587", sec: "STARTTLS" },
  yahoo: { label: "Yahoo Mail", host: "smtp.mail.yahoo.com", port: "465", sec: "SSL/TLS" },
  other: { label: "your provider", host: "", port: "587", sec: "STARTTLS" },
};
const providerOfHost = (host: string | null | undefined): string => Object.entries(PRESET).find(([k, p]) => k !== "other" && p.host === host)?.[0] ?? "other";
const providerOfDiscovery = (host: string, source: string): string => (source === "guess" ? "other" : providerOfHost(host));

const ERR: Record<string, string> = {
  auth_failed: "The mail server refused the login. Check the email address and password.",
  connect_failed: "Could not connect to the mail server. Check the server settings.",
  sender_refused: "The mail server does not allow this sender address for this login.",
  recipient_refused: "The mail server refused the test message.",
  test_send_failed: "The login worked but the mail server did not accept the test message.",
  smtp_error: "The mail server answered with an error.",
  reauthorization_required: "The sign-in expired or was revoked. Sign in again.",
  oauth_failed: "The provider refused the sign-in. Try again.",
  oauth_not_configured: "Sign-in with this provider is not set up on this server yet. Use a password instead.",
};
/** Why a Google / Microsoft sign-in did not finish (the address bar carries ?oauth=error&code=...). */
const OAUTH_ERR: Record<string, string> = {
  cancelled: "Sign-in was cancelled. Nothing was connected.",
  wrong_account: "You signed in with a different account than the email address entered. Sign in with that account.",
  send_permission_not_granted: "Permission to send email was not granted. Sign in again and allow sending.",
  no_refresh_token: "The provider did not allow ongoing access. Sign in again and accept the permission.",
  expired_state: "That sign-in took too long. Start again.",
  invalid_state: "That sign-in could not be verified. Start again.",
  code_exchange_failed: "The provider did not accept the sign-in. Try again.",
  identity_failed: "Could not confirm which account signed in. Try again.",
  provider_unreachable: "Could not reach the provider. Try again in a moment.",
  credential_storage_unavailable: "Credential storage is not configured on this server.",
  already_connected: "That email address is already connected. Use Edit on its row.",
  master_exists: "A master email is already connected. Use Edit on its row.",
  save_failed: "The account could not be saved. Nothing was connected.",
  not_configured: "Sign-in with this provider is not set up on this server yet.",
};
const oauthProviderOf = (a: { transport?: string | null }): "google" | "microsoft" | null => (a.transport === "gmail_api" ? "google" : a.transport === "graph" ? "microsoft" : null);
const names = (ds: string[]) => ds.map((k) => DN[k] ?? k).join(", ");
const ordered = (ds: string[]) => DEPTS.map(([k]) => k).filter((k) => ds.includes(k));
const when = (iso: string | null) => {
  if (!iso) return "not tested yet";
  const d = new Date(iso);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) + ", " + d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
};
function messageOf(err: unknown): string {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try {
    const d = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof d === "string") return d;
    if (d && typeof d === "object" && "message" in d) return String((d as { message: unknown }).message);
  } catch { /* plain text */ }
  return raw;
}

function Sprite() {
  return (
    <svg style={{ display: "none" }} xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <symbol id="ces-mail" viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2" /><path d="m22 6-10 7L2 6" /></symbol>
      <symbol id="ces-building" viewBox="0 0 24 24"><rect x="4" y="2" width="16" height="20" rx="2" /><path d="M9 22v-4h6v4M8 6h.01M12 6h.01M16 6h.01M8 10h.01M12 10h.01M16 10h.01M8 14h.01M12 14h.01M16 14h.01" /></symbol>
      <symbol id="ces-eye" viewBox="0 0 24 24"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></symbol>
      <symbol id="ces-eyeoff" viewBox="0 0 24 24"><path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4M6.6 6.6A17 17 0 0 0 2 12s3.6 7 10 7a9.7 9.7 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2" /></symbol>
      <symbol id="ces-plus" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14" /></symbol>
      <symbol id="ces-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" /><path d="M12 11v5m0-8h.01" /></symbol>
      <symbol id="ces-ok" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" /><path d="m8 12 3 3 5-6" /></symbol>
      <symbol id="ces-check" viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5" /></symbol>
      <symbol id="ces-x" viewBox="0 0 24 24"><path d="M18 6 6 18M6 6l12 12" /></symbol>
      <symbol id="ces-lock" viewBox="0 0 24 24"><rect x="3" y="11" width="18" height="11" rx="2" /><path d="M7 11V7a5 5 0 0 1 10 0v4" /></symbol>
      <symbol id="ces-down" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6" /></symbol>
      <symbol id="ces-send" viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4Z" /><path d="M22 2 11 13" /></symbol>
      <symbol id="ces-trash" viewBox="0 0 24 24"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" /></symbol>
      <symbol id="ces-edit" viewBox="0 0 24 24"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" /></symbol>
      <symbol id="ces-pause" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" /><path d="M10 15V9M14 15V9" /></symbol>
      <symbol id="ces-play" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" /><path d="m10 8 6 4-6 4Z" /></symbol>
      <symbol id="ces-g" viewBox="0 0 24 24"><path d="M21 12.2c0-.7-.1-1.3-.2-1.9H12v3.6h5a4.3 4.3 0 0 1-1.9 2.8v2.3h3A9 9 0 0 0 21 12.2Z" /><path d="M12 21a8.9 8.9 0 0 0 6.1-2.2l-3-2.3a5.6 5.6 0 0 1-8.3-2.9H3.7v2.4A9 9 0 0 0 12 21Z" /><path d="M6.8 13.6a5.4 5.4 0 0 1 0-3.4V7.8H3.7a9 9 0 0 0 0 8.2Z" /><path d="M12 6.6a4.9 4.9 0 0 1 3.4 1.3l2.6-2.6A8.7 8.7 0 0 0 12 3a9 9 0 0 0-8.3 4.8l3.1 2.4A5.4 5.4 0 0 1 12 6.6Z" /></symbol>
      <symbol id="ces-ms" viewBox="0 0 24 24"><rect x="3" y="3" width="8" height="8" /><rect x="13" y="3" width="8" height="8" /><rect x="3" y="13" width="8" height="8" /><rect x="13" y="13" width="8" height="8" /></symbol>
    </svg>
  );
}

type Toast = { id: number; text: string; icon: string };

type LineProps = {
  dept: boolean; account?: EmailAccount; accounts: EmailAccount[]; hasMaster: boolean; oauthAvail: { google: boolean; microsoft: boolean }; placeholder: string; label: string; focus?: boolean;
  onCancel?: () => void; onSaved: (r: { moved: string[]; email: string; departments: string[] }) => void; idp: string;
};

/** One-line connect form: the master (no departments) or a department account. */
function LineForm({ dept, account, accounts, hasMaster, oauthAvail, placeholder, label, focus, onCancel, onSaved, idp }: LineProps) {
  const editing = !!account;
  const [email, setEmail] = useState(account?.email_address ?? "");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [picked, setPicked] = useState<string[]>(account?.departments ?? []);
  const [popOpen, setPopOpen] = useState(false);
  const [need, setNeed] = useState(false);
  const [emailErr, setEmailErr] = useState(false);
  const accountOAuth = account ? oauthProviderOf(account) : null;               // the account is signed in with Google or Microsoft
  const [provider, setProvider] = useState<string | null>(account ? (accountOAuth ?? providerOfHost(account.host)) : null);
  const [pwChosen, setPwChosen] = useState<boolean>(!!account && !accountOAuth);   // "Use a password instead" (an existing password account keeps its password)
  const [looking, setLooking] = useState<string | null>(null);
  const [srvOpen, setSrvOpen] = useState(false);
  const [host, setHost] = useState(account?.host ?? "");
  const [port, setPort] = useState(String(account?.port ?? 587));
  const [sec, setSec] = useState(account?.security === "tls" ? "SSL/TLS" : "STARTTLS");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const msbRef = useRef<HTMLButtonElement>(null);
  const timer = useRef<number | undefined>(undefined);
  const discoverSeq = useRef(0);

  const ownerOf = (k: string) => accounts.find((a) => !a.is_master && a.departments.includes(k));

  useEffect(() => { if (focus) window.setTimeout(() => (dept && !email ? msbRef.current : emailRef.current)?.focus(), 0); /* eslint-disable-next-line */ }, []);
  useEffect(() => {
    if (!popOpen) return;
    const close = () => setPopOpen(false);
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setPopOpen(false); msbRef.current?.focus(); } };
    document.addEventListener("click", close); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("click", close); document.removeEventListener("keydown", key); };
  }, [popOpen]);

  const applyPreset = (key: string) => {
    const p = PRESET[key]; if (key !== provider) setPwChosen(false); setProvider(key); setHost(p.host); setPort(p.port); setSec(p.sec); setLooking(null);
    if (key === "other") setSrvOpen(true);
  };
  const detect = (value: string) => {
    window.clearTimeout(timer.current); setEmailErr(false); setErr(null);
    const m = /^[^\s@]+@([^\s@]+\.[a-z]{2,})$/i.exec(value.trim());
    if (!m) { setProvider(null); setLooking(null); return; }
    const domain = m[1].toLowerCase(); setLooking(domain);
    const seq = ++discoverSeq.current;
    timer.current = window.setTimeout(async () => {
      try {
        const d = await emailDiscover(value.trim());
        if (seq !== discoverSeq.current) return;
        const key = providerOfDiscovery(d.host, d.source);
        if (key === "other") applyPreset("other");
        else { if (key !== provider) setPwChosen(false); setProvider(key); setHost(d.host); setPort(String(d.port)); setSec(d.security === "tls" ? "SSL/TLS" : "STARTTLS"); setLooking(null); }
      } catch { if (seq === discoverSeq.current) applyPreset("other"); }
    }, 650);
  };

  const oauthProvider = provider === "google" || provider === "microsoft" ? provider : null;
  const oauthMode = !!oauthProvider && oauthAvail[oauthProvider] && !pwChosen && !looking;
  const startOAuth = async () => {
    if (busy || !oauthProvider) return;
    setErr(null);
    const em = email.trim();
    if (dept && !picked.length) { setNeed(true); setPopOpen(true); return; }
    if (!em) { setEmailErr(true); emailRef.current?.focus(); return; }
    setBusy(true);
    try {
      const r = await emailOAuthStart({ provider: oauthProvider, email: em, departments: dept ? ordered(picked) : [], is_master: !dept, mailbox_id: account?.id ?? null });
      window.location.assign(r.url);                                              // the provider's sign-in page; it returns to this page when done
    } catch (e) { setErr(messageOf(e)); setBusy(false); }
  };

  const submit = async () => {
    if (busy) return;
    setErr(null);
    const em = email.trim();
    if (dept && !picked.length) { setNeed(true); setPopOpen(true); return; }
    if (!em) { setEmailErr(true); emailRef.current?.focus(); return; }
    const sameSignedIn = !!account && !!accountOAuth && account.email_address.toLowerCase() === em.toLowerCase();
    if (oauthMode && !sameSignedIn) { await startOAuth(); return; }              // the sign-in itself connects and tests the account
    setBusy(true);
    let h = host.trim(), pt = port, sc = sec;
    if (sameSignedIn) { h = ""; }                     // keep the signed-in connection; only the departments change
    if (!h && !sameSignedIn) {                        // clicked before the provider lookup finished: look it up now
      window.clearTimeout(timer.current);
      try {
        const d = await emailDiscover(em);
        const key = providerOfDiscovery(d.host, d.source);
        if (key !== "other") { setProvider(key); setHost(d.host); setPort(String(d.port)); setSec(d.security === "tls" ? "SSL/TLS" : "STARTTLS"); setLooking(null); h = d.host; pt = String(d.port); sc = d.security === "tls" ? "SSL/TLS" : "STARTTLS"; }
      } catch { /* handled below */ }
      if (!h) { applyPreset("other"); setBusy(false); setErr("Enter the outgoing server under Server settings."); return; }
    }
    if (sameSignedIn) { pt = "587"; sc = "STARTTLS"; }
    const body = { email: em, password, host: h, port: Number(pt) || 587, security: (sc === "SSL/TLS" ? "tls" : "starttls") as "tls" | "starttls", departments: dept ? ordered(picked) : [], is_master: !dept };
    try {
      const r = account ? await emailEditAccount(account.id, body) : await emailCreateAccount(body);
      if (!r.ok) { setErr(ERR[r.error_class ?? ""] ?? "The connection test failed."); return; }
      setPassword("");
      onSaved({ moved: r.moved, email: em, departments: body.departments });
    } catch (e) { setErr(messageOf(e)); } finally { setBusy(false); }
  };

  const sub = (k: string): ReactNode => {
    const o = ownerOf(k); const on = picked.includes(k);
    if (o && account && o.id === account.id) return <small>This account</small>;
    if (o) return on ? <small className="ces-mv">Moves here from {o.email_address}</small> : <small>Uses {o.email_address}</small>;
    return <small>{hasMaster ? "Not configured · uses the master email" : "Not configured"}</small>;
  };
  const deptLabel = picked.length ? names(ordered(picked)) : null;
  const ph = !email && picked.length && !editing ? EX[ordered(picked)[0]] : placeholder;

  return (
    <div>
      <div className={`ces-line ${dept ? "ces-d" : "ces-m"}`}>
        {dept && (
          <div className="ces-ms">
            <button type="button" ref={msbRef} className={`ces-field ces-msbtn${need && !picked.length ? " ces-need" : ""}`} id={`${idp}msb`} aria-haspopup="true" aria-expanded={popOpen}
              onClick={(e) => { e.stopPropagation(); setPopOpen(!popOpen); }}>
              <span>{deptLabel ?? <span className="ces-ph">Select departments</span>}</span><svg className="ces-dd"><use href="#ces-down" /></svg>
            </button>
            {popOpen && (
              <div className="ces-mspop" role="group" aria-label="Departments" onClick={(e) => e.stopPropagation()}>
                {DEPTS.map(([k, n]) => (
                  <label className="ces-msi" key={k}>
                    <input type="checkbox" value={k} checked={picked.includes(k)} onChange={(e) => { setNeed(false); setPicked(e.target.checked ? [...picked, k] : picked.filter((x) => x !== k)); }} />
                    <span><b>{n}</b>{sub(k)}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
        )}
        <div>
          <label className="ces-sr" htmlFor={`${idp}em`}>Email address</label>
          <div className={`ces-field${emailErr ? " ces-err" : ""}`}>
            <input id={`${idp}em`} ref={emailRef} type="email" placeholder={ph} value={email} autoComplete="off" onChange={(e) => { setEmail(e.target.value); detect(e.target.value); }} />
          </div>
        </div>
        {oauthMode && oauthProvider && (
          <button type="button" className={`ces-oauthbtn${accountOAuth && !err ? " ces-done" : ""}`} id={`${idp}oa`} disabled={busy} onClick={startOAuth}>
            {accountOAuth === oauthProvider && account?.status !== "bad"
              ? (<><svg><use href="#ces-check" /></svg>Signed in</>)
              : (<><svg><use href={`#ces-${oauthProvider === "google" ? "g" : "ms"}`} /></svg>{accountOAuth === oauthProvider ? "Sign in again with" : "Sign in with"} {oauthProvider === "google" ? "Google" : "Microsoft"}</>)}
          </button>
        )}
        <div hidden={oauthMode}>
          <label className="ces-sr" htmlFor={`${idp}pw`}>Email password</label>
          <div className="ces-field">
            <input id={`${idp}pw`} type={showPw ? "text" : "password"} placeholder={editing ? "Password (leave empty to keep)" : "Password"} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            <button className="ces-ib" type="button" aria-label="Show password" onClick={() => setShowPw(!showPw)}><svg><use href={`#ces-${showPw ? "eyeoff" : "eye"}`} /></svg></button>
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="ces-btn ces-pri" type="button" id={`${idp}go`} disabled={busy} onClick={submit}>
            {busy ? (<><span className="ces-spin" />Testing…</>) : label}
          </button>
          {onCancel && <button className="ces-btn ces-ghost" type="button" onClick={onCancel}>Cancel</button>}
        </div>
      </div>
      <div className="ces-under">
        <span className={`ces-det${provider && !looking ? " ces-found" : ""}`} data-testid="detection">
          {looking ? (<><span className="ces-spin" />Looking up {looking}…</>)
            : provider === "other" ? (<><svg><use href="#ces-info" /></svg>Provider not found. Enter the server settings.</>)
            : provider ? (<><svg><use href="#ces-ok" /></svg>Detected: <b>{PRESET[provider].label}</b></>)
            : (<><svg><use href="#ces-info" /></svg>Your email provider will be detected automatically.</>)}
        </span>
        <button className="ces-linkbtn" type="button" onClick={() => setSrvOpen(!srvOpen)}>Server settings</button>
        {oauthMode && <button className="ces-linkbtn" type="button" onClick={() => { setPwChosen(true); window.setTimeout(() => document.getElementById(`${idp}pw`)?.focus(), 0); }}>Use a password instead</button>}
      </div>
      {srvOpen && (
        <div className="ces-srv">
          <div><label className="ces-sr" htmlFor={`${idp}h`}>Outgoing server</label><div className="ces-field"><input id={`${idp}h`} placeholder="Outgoing server, e.g. smtp.yourprovider.com" value={host} onChange={(e) => setHost(e.target.value)} /></div></div>
          <div><label className="ces-sr" htmlFor={`${idp}p`}>Port</label><div className="ces-field"><input id={`${idp}p`} inputMode="numeric" placeholder="Port" value={port} onChange={(e) => setPort(e.target.value)} /></div></div>
          <div><label className="ces-sr" htmlFor={`${idp}s`}>Security</label>
            <div className="ces-field"><select id={`${idp}s`} value={sec} onChange={(e) => setSec(e.target.value)}><option>STARTTLS</option><option>SSL/TLS</option></select><svg className="ces-dd"><use href="#ces-down" /></svg></div></div>
        </div>
      )}
      {err && <p className="ces-err" role="alert"><svg><use href="#ces-x" /></svg><span>{err}</span></p>}
    </div>
  );
}

function Pill({ a }: { a: EmailAccount }) {
  if (a.status === "off") return <span className="ces-pill ces-off"><svg><use href="#ces-pause" /></svg>Disabled</span>;
  return a.status === "ok" ? <span className="ces-pill ces-ok"><svg><use href="#ces-check" /></svg>Can send</span> : <span className="ces-pill ces-bad"><svg><use href="#ces-x" /></svg>Test failed</span>;
}

/** The whole page content. ``onSkip`` is given when it is a step of company setup (shows Skip for now). */
export function CompanyEmailSettingsPanel({ onSkip }: { onSkip?: () => void }) {
  const [data, setData] = useState<EmailSettingsOverview | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [masterEditing, setMasterEditing] = useState(false);
  const [creating, setCreating] = useState(false);
  const [editId, setEditId] = useState<number | null>(null);
  const [testing, setTesting] = useState<number | null>(null);
  const [confirm, setConfirm] = useState<{ title: string; body: string; account: EmailAccount } | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const seq = useRef(1);
  const first = useRef(true);

  const toast = useCallback((text: string, icon = "check") => {
    const id = seq.current++; setToasts((t) => [...t, { id, text, icon }]);
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3800);
  }, []);
  const load = useCallback(async () => {
    try {
      const d = await emailOverview(); setData(d); setLoadError(null);
      if (first.current) { first.current = false; setCreating(d.mailboxes.filter((m) => !m.is_master).length === 0); }
    } catch (e) { setLoadError(messageOf(e)); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {                                    // coming back from Google / Microsoft: ?oauth=ok|error&code=...
    const q = new URLSearchParams(window.location.search);
    const res = q.get("oauth");
    if (!res) return;
    window.history.replaceState(null, "", window.location.pathname);
    if (res === "ok") { const moved = (q.get("moved") ?? "").split(",").filter(Boolean); toast(`Connected ${q.get("email") ?? "the account"}. Test email sent.` + (moved.length ? ` ${names(moved)} moved to it.` : ""), "check"); }
    else { const c = q.get("code") ?? ""; toast(OAUTH_ERR[c] ?? ERR[c] ?? "The sign-in did not finish. Nothing was connected.", "x"); }
    void load();
  }, [toast, load]);
  useEffect(() => {
    if (!confirm) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setConfirm(null); };
    document.addEventListener("keydown", key); return () => document.removeEventListener("keydown", key);
  }, [confirm]);

  const oauthAvail = data?.oauth ?? { google: false, microsoft: false };
  const all = data?.mailboxes ?? [];
  const master = all.find((m) => m.is_master) ?? null;
  const masterOn = !!master && master.status !== "off";
  const accts = all.filter((m) => !m.is_master);
  const idx = (a: EmailAccount) => (a.departments.length ? DEPTS.findIndex((d) => d[0] === ordered(a.departments)[0]) : 99);
  const sorted = [...accts].sort((a, b) => idx(a) - idx(b));
  const covered = new Set(accts.flatMap((a) => a.departments)).size;

  const test = async (a: EmailAccount) => {
    setTesting(a.id);
    try {
      const r = await emailTestAccount(a.id);
      toast(r.ok ? `Test email sent from ${a.email_address}` : `${a.email_address}: test failed`, r.ok ? "check" : "x");
    } catch (e) { toast(messageOf(e), "x"); } finally { setTesting(null); void load(); }
  };
  const toggle = async (a: EmailAccount) => {
    try { if (a.status === "off") await emailEnable(a.id); else await emailDisable(a.id); toast(`${a.is_master ? "Master email" : a.email_address} ${a.status === "off" ? "enabled" : "disabled"}`, a.status === "off" ? "check" : "pause"); }
    catch (e) { toast(messageOf(e), "x"); } finally { void load(); }
  };
  const askDelete = (a: EmailAccount) => {
    const body = a.is_master
      ? "Departments without their own account won't be able to send email until you connect a master email again."
      : (a.departments.length ? `${names(a.departments)} will send from ${masterOn ? `the master email (${master!.email_address})` : "no email (no master email is set up)"}.` : "No department uses it.") + " You can create it again later.";
    setConfirm({ title: `Delete ${a.is_master ? "the master email" : a.email_address}?`, body, account: a });
  };
  const doDelete = async () => {
    const a = confirm!.account; setConfirm(null);
    try { await emailDelete(a.id); toast(`${a.is_master ? "Master email" : a.email_address} deleted`, "trash"); if (!a.is_master && accts.length <= 1) setCreating(true); }
    catch (e) { toast(messageOf(e), "x"); } finally { void load(); }
  };

  const row = (a: EmailAccount) => {
    const isOff = a.status === "off";
    return (
      <div className={`ces-rowi${isOff ? " ces-off" : ""}`} key={a.id} data-testid={`account-${a.id}`}>
        <span className="ces-dn">
          {a.is_master ? "Master" : a.departments.length ? ordered(a.departments).map((k) => <span className="ces-chip" key={k}>{DN[k]}</span>) : <span className="ces-chip" style={{ background: "var(--soft)", color: "var(--muted)" }}>No departments</span>}
        </span>
        <span className="ces-em">{a.email_address}<small>{PRESET[oauthProviderOf(a) ?? providerOfHost(a.host)].label}{oauthProviderOf(a) ? ` · signed in with ${oauthProviderOf(a) === "google" ? "Google" : "Microsoft"}` : ""} · tested {when(a.last_ok_at)}</small></span>
        <Pill a={a} />
        <span className="ces-acts">
          <button className="ces-btn ces-sm" type="button" disabled={isOff || testing === a.id} onClick={() => test(a)}>{testing === a.id ? (<><span className="ces-spin" />Testing</>) : (<><svg><use href="#ces-send" /></svg>Test</>)}</button>
          <button className="ces-btn ces-sm" type="button" onClick={() => { if (a.is_master) setMasterEditing(true); else { setEditId(a.id); setCreating(false); } }}><svg><use href="#ces-edit" /></svg>Edit</button>
          <button className="ces-btn ces-sm" type="button" onClick={() => toggle(a)}><svg><use href={`#ces-${isOff ? "play" : "pause"}`} /></svg>{isOff ? "Enable" : "Disable"}</button>
          <button className="ces-btn ces-sm ces-danger" type="button" onClick={() => askDelete(a)}><svg><use href="#ces-trash" /></svg>Delete</button>
        </span>
        {!isOff && a.status === "bad" && a.last_error_class === "reauthorization_required" && <span className="ces-note ces-bad">The {oauthProviderOf(a) === "google" ? "Google" : "Microsoft"} sign-in expired or was revoked. Edit this account and sign in again. Emails from it are on hold.</span>}
        {a.is_master && isOff && <span className="ces-note ces-off">Disabled. Departments without their own account can't send email until you enable it.</span>}
        {a.is_master && !isOff && a.status === "bad" && <span className="ces-note ces-bad">The last test failed. Emails from the master account are on hold until it is fixed.</span>}
        {!a.is_master && !a.departments.length && <span className="ces-note ces-off">No department uses this email any more. Edit it to choose departments, or delete it.</span>}
        {!a.is_master && isOff && a.departments.length > 0 && <span className="ces-note ces-off">Disabled. {names(a.departments)} {masterOn ? `send from the master email (${master!.email_address}) while this is disabled.` : "have no email to send from while this is disabled."}</span>}
      </div>
    );
  };

  return (
    <div className="ces">
      <Sprite />
      <main className="ces-main">
        <header>
          <h1 className="ces-h1">Company Email Settings</h1>
          <p className="ces-intro">Connect and manage email accounts for your company's business correspondence.</p>
        </header>
        {loadError && <p className="ces-err" role="alert"><svg><use href="#ces-x" /></svg><span>{loadError}</span></p>}

        <div className="ces-either"><svg><use href="#ces-info" /></svg><span><b>Use one master email for everything, or a separate email for each department, or both.</b> If you set up a master email, that's all you need. You can add department emails any time later.</span></div>

        <section className="ces-card" aria-labelledby="ces-mh">
          <div className="ces-sec">
            <div className="ces-ic"><svg><use href="#ces-mail" /></svg></div>
            <div><h2 id="ces-mh">Master Company Email <span className="ces-tag">Optional</span></h2>
              <p>One email account for all outgoing correspondence: HR, Payroll, Dispatch, Accounting, Onboarding and other departments. Departments without their own account use it.</p></div>
          </div>
          <div id="ces-master">
            {data && (!master || masterEditing) && (
              <LineForm key={master ? `m${master.id}` : "m-new"} idp="m_" dept={false} account={master ?? undefined} accounts={all} hasMaster={masterOn} oauthAvail={oauthAvail} focus={masterEditing}
                placeholder="info@yourcompany.com" label={master ? "Save and test" : "Test and connect"} onCancel={master ? () => setMasterEditing(false) : undefined}
                onSaved={() => { const was = !!master; setMasterEditing(false); toast(was ? "Master email updated" : "Master email connected. Every department can send now."); void load(); }} />
            )}
            {data && master && !masterEditing && <div className="ces-rows" style={{ margin: 0 }}>{row(master)}</div>}
          </div>
        </section>

        <section className="ces-card" aria-labelledby="ces-dh">
          <div className="ces-sec">
            <div className="ces-ic ces-g"><svg><use href="#ces-building" /></svg></div>
            <div><h2 id="ces-dh">Department Accounts <span className="ces-tag">{accts.length ? `${covered} of ${DEPTS.length} departments` : "Optional"}</span></h2>
              <p>If a department has its own email address, connect it here. That department sends from its own email instead of the master email.</p></div>
          </div>
          <div id="ces-dlist">
            {sorted.length > 0 && (
              <div className="ces-rows">
                {sorted.map((a) => editId === a.id ? (
                  <div className="ces-rowi ces-editing" key={a.id}>
                    <LineForm idp="e_" dept account={a} accounts={all} hasMaster={masterOn} oauthAvail={oauthAvail} focus placeholder="" label="Save and test" onCancel={() => setEditId(null)}
                      onSaved={({ moved, email }) => { setEditId(null); toast(moved.length ? `Saved. ${names(moved)} moved to ${email}` : "Account saved"); void load(); }} />
                  </div>
                ) : row(a))}
              </div>
            )}
          </div>
          {creating && (
            <div className="ces-formbox">
              <div className="ces-ft"><span>{accts.length ? "Create another department account" : "Create a department account"}</span></div>
              <LineForm idp="c_" dept accounts={all} hasMaster={masterOn} oauthAvail={oauthAvail} focus={accts.length > 0} placeholder="hr@yourcompany.com" label="Create" onCancel={accts.length ? () => setCreating(false) : undefined}
                onSaved={({ moved, email, departments }) => { setCreating(false); toast(`Created. ${names(departments)} now send${departments.length === 1 ? "s" : ""} from ${email}` + (moved.length ? " (moved from another account)" : "")); void load(); }} />
            </div>
          )}
          {!creating && accts.length > 0 && (
            <button className="ces-addmore" type="button" onClick={() => { setCreating(true); setEditId(null); }}><svg><use href="#ces-plus" /></svg>Create another one</button>
          )}
          <p className="ces-lockline"><svg><use href="#ces-lock" /></svg>Passwords are stored encrypted and never shown again, not even to admins.</p>
        </section>

        {!onSkip && all.length > 0 && <RoutingTestCard />}

        {onSkip && (
          <div><button className="ces-btn" type="button" onClick={onSkip}>{all.length ? "Finish setup" : "Skip for now"}</button></div>
        )}
      </main>

      {confirm && (
        <div className="ces-scrim" onMouseDown={(e) => { if (e.target === e.currentTarget) setConfirm(null); }}>
          <div className="ces-dlg" role="dialog" aria-modal="true" aria-labelledby="ces-dlgT">
            <h3 id="ces-dlgT">{confirm.title}</h3><p>{confirm.body}</p>
            <div className="ces-foot"><button className="ces-btn" autoFocus onClick={() => setConfirm(null)}>Cancel</button><button className="ces-btn ces-pri" style={{ background: "var(--bad)", borderColor: "var(--bad)" }} onClick={doDelete}>Delete</button></div>
          </div>
        </div>
      )}
      <div className="ces-toasts" aria-live="polite">{toasts.map((t) => <div className="ces-toast" key={t.id}><svg><use href={`#ces-${t.icon}`} /></svg><span>{t.text}</span></div>)}</div>
    </div>
  );
}

export default function CompanyEmailSettingsPage() {
  return <CompanyEmailSettingsPanel />;
}
