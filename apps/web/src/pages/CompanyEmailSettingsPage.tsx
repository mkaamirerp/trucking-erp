import { useCallback, useEffect, useState } from "react";
import {
  emailActivateConfig, emailChangeDepartments, emailCreateMailbox, emailDisable, emailDiscover, emailEnable, emailNewConfig, emailOverview,
  emailRemove, emailRetest, type EmailDiscovery, type EmailMailbox, type EmailSettingsOverview,
} from "../api";
import EmailActionRequired from "../components/EmailActionRequired";

/**
 * Company Email Settings, following the owner-approved reference (docs/email/COMPANY_EMAIL_SETTINGS_UI_INSTRUCTIONS.md):
 * Master Company Email on top, Departmental Emails optional below. Accounts are existing provider mailboxes; TruckERP does not create them.
 * Nothing is saved as working until the real test (login AND a test message) passed and the person clicked Save & Activate.
 */
const INPUT = "w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-2 text-sm text-[var(--trk-text)]";
const LABEL = "block text-sm font-semibold text-[var(--trk-text)] mb-1";
const BUTTON = "rounded-lg border border-blue-500 bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50";
const QUIET = "rounded-lg border border-[var(--trk-border)] px-3 py-1.5 text-sm text-[var(--trk-text)] disabled:opacity-50";
const MUTED = "text-sm text-[var(--trk-text-muted)]";

const ERR: Record<string, string> = {
  auth_failed: "The mail server refused the login. Check the email address and password.",
  connect_failed: "Could not connect to the mail server. Check the server, port and security under Advanced.",
  sender_refused: "The mail server does not allow this sender address for this login.",
  recipient_refused: "The mail server refused the test message recipient.",
  test_send_failed: "The login worked but the mail server did not accept the test message.",
  smtp_error: "The mail server answered with an error.",
};

type Detail = { message: string; conflicts?: { module: string; current: string }[]; departments?: string[] };
function detailOf(err: unknown): Detail {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try {
    const d = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof d === "string") return { message: d };
    if (d && typeof d === "object") return d as Detail;
  } catch { /* not JSON */ }
  return { message: raw };
}

const EXAMPLES = [
  { name: "Human Resources", address: "hr@yourcompany.com", text: "Employment offers, contracts, onboarding documents and employee correspondence." },
  { name: "Payroll", address: "payroll@yourcompany.com", text: "Driver settlements, pay statements, deductions and payroll correspondence." },
  { name: "Dispatch", address: "dispatch@yourcompany.com", text: "Load assignments, trip instructions, rate confirmations and broker correspondence." },
];

function badge(m: EmailMailbox): { text: string; cls: string } {
  if (m.lifecycle === "suspended") return { text: "Disabled", cls: "border-[var(--trk-border)] text-[var(--trk-text-muted)]" };
  if (m.ready && m.health === "failed") return { text: "Needs attention", cls: "border-red-500/60 text-red-300" };
  if (m.ready) return { text: "Connected", cls: "border-emerald-500/60 text-emerald-300" };
  return { text: "Not connected", cls: "border-[var(--trk-border)] text-[var(--trk-text-muted)]" };
}

function AccountForm({ role, mailbox, modules, onDone, onCancel }: {
  role: "master" | "department"; mailbox: EmailMailbox | null; modules: { code: string; label: string }[]; onDone: () => void; onCancel: () => void;
}) {
  const [address, setAddress] = useState(mailbox?.email_address ?? "");
  const [password, setPassword] = useState("");
  const [depts, setDepts] = useState<string[]>(mailbox?.departments ?? []);
  const [disc, setDisc] = useState<EmailDiscovery | null>(null);
  const [adv, setAdv] = useState(false);
  const [host, setHost] = useState(mailbox?.host ?? "");
  const [port, setPort] = useState(String(mailbox?.port ?? 587));
  const [security, setSecurity] = useState(mailbox?.security ?? "starttls");
  const [username, setUsername] = useState(mailbox?.username ?? "");
  const [sendTo, setSendTo] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [configId, setConfigId] = useState<number | null>(null);
  const [mailboxId, setMailboxId] = useState<number | null>(mailbox?.id ?? null);
  const [confirm, setConfirm] = useState<Detail | null>(null);

  const find = async (): Promise<EmailDiscovery | null> => {
    try {
      const d = await emailDiscover(address.trim());
      setDisc(d); setHost(d.host); setPort(String(d.port)); setSecurity(d.security);
      if (!username) setUsername(address.trim());
      return d;
    } catch (e) { setError(detailOf(e).message); return null; }
  };
  const test = async () => {
    setBusy(true); setError(null); setConfigId(null);
    try {
      let h = host, p = port, sec = security;
      if (!h.trim()) {                               // the person never left the address field: detect the provider now
        const d = await find();
        if (!d) return;
        h = d.host; p = String(d.port); sec = d.security;
      }
      const id = mailboxId ?? (await emailCreateMailbox(address.trim(), address.trim())).mailbox_id;
      setMailboxId(id);
      const r = await emailNewConfig(id, { host: h.trim(), port: Number(p), security: sec, username: (username || address).trim(), password, sender_address: address.trim(), send_to: (sendTo || address).trim() });
      if (!r.verified) { setError(ERR[r.error_class ?? ""] ?? "The connection test failed."); return; }
      setConfigId(r.config_id);
    } catch (e) { setError(detailOf(e).message); } finally { setBusy(false); }
  };
  const activate = async (replace: boolean) => {
    if (configId === null) return;
    setBusy(true); setError(null);
    try {
      await emailActivateConfig(configId, { role, departments: role === "department" ? depts : [], replace });
      setPassword(""); setConfirm(null); onDone();
    } catch (e) {
      const d = detailOf(e);
      if (d.conflicts?.length) setConfirm(d); else setError(d.message);
    } finally { setBusy(false); }
  };
  const label = (code: string) => modules.find((m) => m.code === code)?.label ?? code;
  const canTest = address.includes("@") && password && (role === "master" || depts.length > 0);

  return (
    <div className="rounded-xl border border-[var(--trk-border)] p-4" aria-label={role === "master" ? "Master company email" : "Departmental email"}>
      <label className={LABEL} htmlFor={`ce-address-${role}`}>Email address</label>
      <input id={`ce-address-${role}`} type="email" className={`${INPUT} mb-4`} value={address} disabled={!!mailbox} placeholder={role === "master" ? "info@yourcompany.com" : "hr@yourcompany.com"}
        onChange={(e) => { setAddress(e.target.value); setConfigId(null); }} onBlur={() => address.includes("@") && !disc && find()} />
      <label className={LABEL} htmlFor={`ce-password-${role}`}>Email password</label>
      <input id={`ce-password-${role}`} type="password" autoComplete="new-password" className={`${INPUT} mb-1`} value={password} placeholder="Enter your password"
        onChange={(e) => { setPassword(e.target.value); setConfigId(null); }} />
      <p className={`${MUTED} mb-4`}>{disc ? <span data-testid="discovery">Detected: <strong>{disc.provider}</strong>. {disc.hint}</span> : "Your email provider will be detected automatically."}</p>
      {role === "department" && (
        <fieldset className="mb-4">
          <legend className={LABEL}>Departments that send from this email</legend>
          <div className="grid grid-cols-2 gap-1">
            {modules.map((m) => (
              <label key={m.code} className="flex items-center gap-2 text-sm text-[var(--trk-text)]">
                <input type="checkbox" checked={depts.includes(m.code)} onChange={(e) => { setDepts(e.target.checked ? [...depts, m.code] : depts.filter((d) => d !== m.code)); }} />{m.label}
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <button type="button" className="mb-2 text-xs underline text-[var(--trk-text-muted)]" onClick={() => setAdv(!adv)}>{adv ? "Hide advanced" : "Advanced"}</button>
      {adv && (
        <div className="mb-4 grid grid-cols-2 gap-3">
          <div><label className={LABEL} htmlFor={`ce-host-${role}`}>Server</label><input id={`ce-host-${role}`} className={INPUT} value={host} onChange={(e) => setHost(e.target.value)} /></div>
          <div><label className={LABEL} htmlFor={`ce-port-${role}`}>Port</label><input id={`ce-port-${role}`} className={INPUT} value={port} onChange={(e) => setPort(e.target.value)} /></div>
          <div><label className={LABEL} htmlFor={`ce-sec-${role}`}>Security</label>
            <select id={`ce-sec-${role}`} className={INPUT} value={security} onChange={(e) => setSecurity(e.target.value)}><option value="starttls">STARTTLS</option><option value="tls">SSL/TLS</option></select></div>
          <div><label className={LABEL} htmlFor={`ce-user-${role}`}>Login name</label><input id={`ce-user-${role}`} className={INPUT} value={username} onChange={(e) => setUsername(e.target.value)} /></div>
          <div className="col-span-2"><label className={LABEL} htmlFor={`ce-to-${role}`}>Send the test message to</label>
            <input id={`ce-to-${role}`} type="email" className={INPUT} value={sendTo} placeholder={address || "defaults to this email address"} onChange={(e) => setSendTo(e.target.value)} /></div>
        </div>
      )}
      {error && <p role="alert" className="mb-2 text-sm text-red-300">{error}</p>}
      {configId !== null && !confirm && <p role="status" className="mb-2 text-sm text-emerald-300">Connection successful. A test message was sent to {(sendTo || address).trim()}.</p>}
      {confirm && (
        <div role="alertdialog" className="mb-2 rounded-lg border border-amber-500/60 p-3 text-sm text-amber-200">
          <p>{confirm.conflicts!.map((c) => `${label(c.module)} currently sends from ${c.current}`).join("; ")}. Replace {confirm.conflicts!.length > 1 ? "them" : "it"} with {address.trim()}?</p>
          <div className="mt-2 flex gap-2"><button className={BUTTON} disabled={busy} onClick={() => activate(true)}>Replace and activate</button><button className={QUIET} onClick={() => setConfirm(null)}>Cancel</button></div>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <button className={configId === null ? BUTTON : QUIET} disabled={busy || !canTest} onClick={test}>{busy && configId === null ? "Testing…" : "Test Connection"}</button>
        {configId !== null && !confirm && <button className={BUTTON} disabled={busy} onClick={() => activate(false)}>Save &amp; Activate</button>}
        <button className={QUIET} onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}

function AccountCard({ m, modules, onChanged, onEdit }: { m: EmailMailbox; modules: { code: string; label: string }[]; onChanged: () => void; onEdit: (m: EmailMailbox) => void }) {
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [changing, setChanging] = useState(false);
  const [depts, setDepts] = useState<string[]>(m.departments);
  const [confirm, setConfirm] = useState<Detail | null>(null);
  const [removing, setRemoving] = useState<Detail | null>(null);
  const b = badge(m);
  const label = (code: string) => modules.find((x) => x.code === code)?.label ?? code;
  const run = async (fn: () => Promise<unknown>, ok?: string) => {
    setError(null); setNote(null);
    try { await fn(); if (ok) setNote(ok); onChanged(); } catch (e) { setError(detailOf(e).message); }
  };
  const retest = () => run(async () => {
    const r = await emailRetest(m.id);
    if (!r.ok) throw new Error(JSON.stringify({ detail: ERR[r.error_class ?? ""] ?? "The connection test failed." }));
  }, "Connection is working.");
  const saveDepts = async (replace: boolean) => {
    try { await emailChangeDepartments(m.id, depts, replace); setChanging(false); setConfirm(null); onChanged(); }
    catch (e) { const d = detailOf(e); if (d.conflicts?.length) setConfirm(d); else setError(d.message); }
  };
  const remove = async (confirmed: boolean) => {
    try { await emailRemove(m.id, confirmed); setRemoving(null); onChanged(); }
    catch (e) { const d = detailOf(e); if (d.departments?.length && !confirmed) setRemoving(d); else setError(d.message); }
  };
  return (
    <li className="rounded-lg border border-[var(--trk-border)] p-3" data-testid={`mailbox-${m.id}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-[var(--trk-text)]">{m.email_address}</span>
        {m.is_master && <span className="rounded-full border border-blue-500/60 px-2 py-0.5 text-xs text-blue-300">Master</span>}
        <span className={`rounded-full border px-2 py-0.5 text-xs ${b.cls}`}>{b.text}</span>
      </div>
      {!m.is_master && <p className={MUTED}>{m.departments.length ? `Sends for: ${m.departments.map(label).join(", ")}` : "No departments assigned yet."}</p>}
      {m.legacy_assignments?.length > 0 && <p className="text-xs text-[var(--trk-text-muted)]">Earlier assignment kept: {m.legacy_assignments.join(", ")}. It is no longer a separate department; HR sends this mail.</p>}
      {m.health === "failed" && m.last_error_class && <p className="text-xs text-red-300">{ERR[m.last_error_class] ?? m.last_error_class}</p>}
      {m.lifecycle === "suspended" && m.departments.length > 0 && <p className="text-xs text-amber-200">Disabled: email for these departments will not send until it is enabled again. It does not switch to another mailbox.</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        <button className={QUIET} onClick={() => onEdit(m)}>Edit</button>
        <button className={QUIET} disabled={!m.ready} onClick={retest}>Retest</button>
        {!m.is_master && <button className={QUIET} onClick={() => { setChanging(!changing); setDepts(m.departments); }}>Change Department</button>}
        {m.lifecycle === "suspended" ? <button className={QUIET} onClick={() => run(() => emailEnable(m.id))}>Enable</button> : <button className={QUIET} disabled={!m.ready} onClick={() => run(() => emailDisable(m.id))}>Disable</button>}
        {!m.is_master && <button className={QUIET} onClick={() => remove(false)}>Remove</button>}
      </div>
      {changing && (
        <div className="mt-2 rounded-lg border border-[var(--trk-border)] p-3">
          <div className="grid grid-cols-2 gap-1">
            {modules.map((x) => <label key={x.code} className="flex items-center gap-2 text-sm text-[var(--trk-text)]"><input type="checkbox" checked={depts.includes(x.code)} onChange={(e) => setDepts(e.target.checked ? [...depts, x.code] : depts.filter((d) => d !== x.code))} />{x.label}</label>)}
          </div>
          {confirm && <p role="alertdialog" className="mt-2 text-sm text-amber-200">{confirm.conflicts!.map((c) => `${label(c.module)} currently sends from ${c.current}`).join("; ")}. Replace?</p>}
          <div className="mt-2 flex gap-2"><button className={BUTTON} onClick={() => saveDepts(!!confirm)}>{confirm ? "Replace and save" : "Save departments"}</button><button className={QUIET} onClick={() => { setChanging(false); setConfirm(null); }}>Cancel</button></div>
        </div>
      )}
      {removing && (
        <div role="alertdialog" className="mt-2 rounded-lg border border-amber-500/60 p-3 text-sm text-amber-200">
          <p>{removing.departments!.map(label).join(", ")} will return to the master company email. Sending history is kept. Remove this account?</p>
          <div className="mt-2 flex gap-2"><button className={BUTTON} onClick={() => remove(true)}>Remove account</button><button className={QUIET} onClick={() => setRemoving(null)}>Cancel</button></div>
        </div>
      )}
      {note && <p role="status" className="mt-1 text-xs text-emerald-300">{note}</p>}
      {error && <p role="alert" className="mt-1 text-xs text-red-300">{error}</p>}
    </li>
  );
}

export default function CompanyEmailSettingsPage() {
  const [data, setData] = useState<EmailSettingsOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<{ role: "master" | "department"; mailbox: EmailMailbox | null } | null>(null);
  const load = useCallback(async () => { try { setData(await emailOverview()); setError(null); } catch (e) { setError(detailOf(e).message); } }, []);
  useEffect(() => { void load(); }, [load]);
  const done = () => { setForm(null); void load(); };

  const master = data?.mailboxes.find((m) => m.is_master) ?? null;
  const departmental = data?.mailboxes.filter((m) => !m.is_master) ?? [];
  const modules = data?.modules ?? [];

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <header className="border-b border-[var(--trk-border)] pb-4">
        <h1 className="text-2xl font-semibold text-[var(--trk-text)]">Company Email Settings</h1>
        <p className={MUTED}>Connect and manage email accounts for your company&apos;s business correspondence.</p>
      </header>
      {error && <p role="alert" className="text-sm text-red-300">{error}</p>}

      <section className="space-y-3" aria-label="Master Company Email">
        <h2 className="text-xl font-semibold text-[var(--trk-text)]">Master Company Email</h2>
        <p className="text-sm text-[var(--trk-text)]">Connect one company email account to handle all outgoing correspondence across HR, Payroll, Dispatch, Accounting, Onboarding and other departments.</p>
        <p className="text-sm font-semibold text-[var(--trk-text)]">One email account is all you need to get started.</p>
        {form?.role === "master" ? (
          <AccountForm role="master" mailbox={form.mailbox} modules={modules} onDone={done} onCancel={() => setForm(null)} />
        ) : master ? (
          <ul><AccountCard m={master} modules={modules} onChanged={load} onEdit={(m) => setForm({ role: "master", mailbox: m })} /></ul>
        ) : (
          data && <AccountForm role="master" mailbox={null} modules={modules} onDone={done} onCancel={() => setForm(null)} />
        )}
      </section>

      <hr className="border-[var(--trk-border)]" />

      <section className="space-y-3" aria-label="Departmental Emails">
        <div className="flex items-center gap-3"><h2 className="text-xl font-semibold text-[var(--trk-text)]">Departmental Emails</h2><span className={`ml-auto ${MUTED}`}>Optional</span></div>
        <p className="text-sm text-[var(--trk-text)]">If your company uses separate email addresses for different departments, you can connect them here. Each department will send correspondence from its assigned email address.</p>
        {departmental.length === 0 && (
          <>
            <p className="text-sm font-semibold text-[var(--trk-text)]">Examples of departmental email accounts:</p>
            <ul className="divide-y divide-[var(--trk-border)] rounded-xl border border-[var(--trk-border)] px-4" data-testid="dept-examples">
              {EXAMPLES.map((x) => (
                <li key={x.name} className="py-3"><strong className="text-[var(--trk-text)]">{x.name}</strong><div className="text-sm text-blue-400">{x.address}</div><p className={MUTED}>{x.text}</p></li>
              ))}
            </ul>
            <p className={MUTED}>These are examples only. Connect your own existing email accounts as needed.</p>
          </>
        )}
        {departmental.length > 0 && (
          <ul className="space-y-2">
            {departmental.map((m) => form?.role === "department" && form.mailbox?.id === m.id
              ? <li key={m.id}><AccountForm role="department" mailbox={m} modules={modules} onDone={done} onCancel={() => setForm(null)} /></li>
              : <AccountCard key={m.id} m={m} modules={modules} onChanged={load} onEdit={(x) => setForm({ role: "department", mailbox: x })} />)}
          </ul>
        )}
        {form?.role === "department" && form.mailbox === null
          ? <AccountForm role="department" mailbox={null} modules={modules} onDone={done} onCancel={() => setForm(null)} />
          : <button className={`${QUIET} w-full`} disabled={!master?.ready} title={master?.ready ? undefined : "Connect the master company email first"} onClick={() => setForm({ role: "department", mailbox: null })}>＋ Add Departmental Email</button>}
        <p className="rounded-lg bg-[var(--trk-surface)] p-3 text-sm text-[var(--trk-text-muted)]">Departments without a dedicated email account will automatically use your master company email.</p>
      </section>

      {data && master && (
        <section className="space-y-1" aria-label="Effective routing">
          <h3 className="text-sm font-semibold text-[var(--trk-text)]">Who sends what</h3>
          <ul className="text-sm text-[var(--trk-text)]">
            {data.effective.map((e) => <li key={e.module}>{e.label}: {e.mailbox ?? "—"}{e.override ? "" : " (master)"}{e.override && e.state === "suspended" ? " — disabled" : ""}</li>)}
          </ul>
        </section>
      )}

      <EmailActionRequired title="Email needing action" />
    </div>
  );
}
