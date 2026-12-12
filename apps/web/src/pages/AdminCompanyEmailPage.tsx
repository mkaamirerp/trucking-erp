import { useCallback, useEffect, useState } from "react";
import {
  activateCompanyMailbox, createCompanyMailbox, disableCompanyMailbox, getCompanyEmailOverview, getMailboxAccess,
  grantMailboxAccess, revokeMailboxAccess, saveCompanyEmailMappings, searchMailboxPeople, testCompanyMailbox,
  updateCompanyMailbox, type CompanyEmailOverview, type CompanyMailbox, type MailboxAccessPerson,
} from "../api";
import { useMe } from "../hooks/useMe";

const INPUT =
  "w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-2 text-sm text-[var(--trk-text)] focus:border-amber-500/50 focus:outline-none";
const LABEL = "block text-xs font-medium uppercase tracking-wider text-[var(--trk-text-muted)]";
const BUTTON =
  "rounded-lg border border-amber-500/70 bg-amber-500/15 px-3 py-1.5 text-sm font-semibold text-amber-100 disabled:cursor-not-allowed disabled:opacity-50";
const QUIET = "rounded-lg border border-[var(--trk-border)] px-3 py-1.5 text-sm text-[var(--trk-text)] disabled:cursor-not-allowed disabled:opacity-50";

function message(err: unknown): string {
  const raw = err instanceof Error ? err.message : "Something went wrong.";
  try {
    const detail = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
  } catch {
    /* not JSON */
  }
  return raw;
}

const DEFAULT_PORT: Record<string, number> = { starttls: 587, ssl: 465 };

function statusBadge(m: CompanyMailbox): { text: string; cls: string } {
  if (m.usable) return { text: "Active · ready", cls: "border-emerald-500/60 text-emerald-300" };
  if (m.status === "FAILED") return { text: "Test failed", cls: "border-red-500/60 text-red-300" };
  if (!m.verified) return { text: m.status === "NOT_TESTED" ? "Not tested" : "Needs a new test", cls: "border-amber-500/60 text-amber-200" };
  return { text: "Tested · disabled", cls: "border-[var(--trk-border)] text-[var(--trk-text-muted)]" };
}

type Draft = {
  sender_name: string; sender_email: string; description: string; smtp_host: string; smtp_port: string;
  smtp_username: string; encryption: string; smtp_password: string;
};
const EMPTY: Draft = { sender_name: "", sender_email: "", description: "", smtp_host: "", smtp_port: "587", smtp_username: "", encryption: "starttls", smtp_password: "" };

function draftOf(m: CompanyMailbox): Draft {
  return { sender_name: m.sender_name ?? "", sender_email: m.sender_email, description: m.description ?? "", smtp_host: m.smtp_host,
    smtp_port: String(m.smtp_port), smtp_username: m.smtp_username, encryption: m.encryption, smtp_password: "" };
}

function MailboxForm({ mailbox, onSaved, onCancel }: { mailbox: CompanyMailbox | null; onSaved: (m: CompanyMailbox) => void; onCancel: () => void }) {
  const [d, setD] = useState<Draft>(mailbox ? draftOf(mailbox) : EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof Draft, v: string) => setD((p) => ({ ...p, [k]: v }));
  const ready = d.sender_email.trim() && d.smtp_host.trim() && d.smtp_username.trim() && d.smtp_port && (mailbox?.has_password || d.smtp_password);

  const save = async () => {
    setBusy(true);
    setError(null);
    const body = {
      sender_name: d.sender_name.trim() || null, sender_email: d.sender_email.trim(), description: d.description.trim() || null,
      smtp_host: d.smtp_host.trim(), smtp_port: Number(d.smtp_port), smtp_username: d.smtp_username.trim(), encryption: d.encryption,
      smtp_password: d.smtp_password || null,
    };
    try {
      onSaved(mailbox ? await updateCompanyMailbox(mailbox.id, { ...body, expected_version: mailbox.config_version }) : await createCompanyMailbox(body));
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label={mailbox ? "Edit mailbox" : "Add mailbox"} className="space-y-4 rounded-xl border border-amber-500/40 p-4">
      <h3 className="text-sm font-semibold text-[var(--trk-text)]">{mailbox ? `Edit ${mailbox.sender_email}` : "Add mailbox"}</h3>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="space-y-1"><span className={LABEL}>Sender email address</span>
          <input className={INPUT} type="email" value={d.sender_email} placeholder="hr@yourcompany.com" onChange={(e) => set("sender_email", e.target.value)} /></label>
        <label className="space-y-1"><span className={LABEL}>Sender name</span>
          <input className={INPUT} value={d.sender_name} maxLength={255} placeholder="Your company name" onChange={(e) => set("sender_name", e.target.value)} /></label>
        <label className="space-y-1 sm:col-span-2"><span className={LABEL}>Description / purpose</span>
          <input className={INPUT} value={d.description} maxLength={255} placeholder="For example: HR and onboarding" onChange={(e) => set("description", e.target.value)} /></label>
        <label className="space-y-1"><span className={LABEL}>SMTP server</span>
          <input className={INPUT} value={d.smtp_host} placeholder="smtp.yourprovider.com" onChange={(e) => set("smtp_host", e.target.value)} /></label>
        <div className="grid grid-cols-2 gap-4">
          <label className="space-y-1"><span className={LABEL}>Encryption</span>
            <select className={INPUT} value={d.encryption} onChange={(e) => { set("encryption", e.target.value); set("smtp_port", String(DEFAULT_PORT[e.target.value])); }}>
              <option value="starttls">STARTTLS</option><option value="ssl">SSL/TLS</option>
            </select></label>
          <label className="space-y-1"><span className={LABEL}>Port</span>
            <input className={INPUT} inputMode="numeric" value={d.smtp_port} onChange={(e) => set("smtp_port", e.target.value.replace(/\D/g, ""))} /></label>
        </div>
        <label className="space-y-1"><span className={LABEL}>SMTP username</span>
          <input className={INPUT} value={d.smtp_username} autoComplete="off" placeholder="Usually the email address" onChange={(e) => set("smtp_username", e.target.value)} /></label>
        <label className="space-y-1"><span className={LABEL}>SMTP password</span>
          <input className={INPUT} type="password" value={d.smtp_password} autoComplete="new-password"
            placeholder={mailbox?.has_password ? "Saved. Leave empty to keep it" : "Mailbox password"} onChange={(e) => set("smtp_password", e.target.value)} /></label>
      </div>
      <p className="text-xs text-[var(--trk-text-muted)]">
        Only mailbox settings that affect delivery (address, server, port, encryption, username, password) require a new test. The password is never shown again.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className={BUTTON} disabled={busy || !ready} onClick={() => void save()}>{busy ? "Saving…" : "Save"}</button>
        <button type="button" className={QUIET} disabled={busy} onClick={onCancel}>Cancel</button>
        {error && <span className="text-sm text-red-400">{error}</span>}
      </div>
    </section>
  );
}

function MailboxRow({ m, defaultRecipient, onChange, onEdit }: { m: CompanyMailbox; defaultRecipient: string; onChange: (m: CompanyMailbox) => void; onEdit: () => void }) {
  const [recipient, setRecipient] = useState(defaultRecipient);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (!recipient && defaultRecipient) setRecipient(defaultRecipient); }, [defaultRecipient, recipient]);
  const badge = statusBadge(m);

  const run = async (name: string, fn: () => Promise<CompanyMailbox>) => {
    setBusy(name);
    setError(null);
    try { onChange(await fn()); } catch (err) { setError(message(err)); } finally { setBusy(null); }
  };

  return (
    <li className="space-y-3 rounded-xl border border-[var(--trk-border)] p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-[var(--trk-text)]">{m.sender_email}</p>
          <p className="text-xs text-[var(--trk-text-muted)]">{[m.sender_name, m.description].filter(Boolean).join(" · ") || "No description"}</p>
          <p className="text-xs text-[var(--trk-text-muted)]">{m.provider ?? "SMTP"} · {m.smtp_host}:{m.smtp_port} · {m.encryption === "ssl" ? "SSL/TLS" : "STARTTLS"}</p>
        </div>
        <span className={`rounded-full border px-3 py-1 text-xs font-medium ${badge.cls}`}>{badge.text}</span>
      </div>
      <p className="text-xs text-[var(--trk-text-muted)]">
        {m.last_success_at ? `Last successful test ${new Date(m.last_success_at).toLocaleString()}` : "Never tested successfully"}
        {m.last_tested_at && m.status === "FAILED" ? ` · last attempt ${new Date(m.last_tested_at).toLocaleString()} failed` : ""}
      </p>
      {m.last_test_error && <p className="text-sm text-red-400">{m.last_test_error}</p>}
      <div className="flex flex-wrap items-end gap-3">
        <label className="min-w-[14rem] flex-1 space-y-1"><span className={LABEL}>Send the test to</span>
          <input className={INPUT} type="email" aria-label={`Test recipient for ${m.sender_email}`} value={recipient} onChange={(e) => setRecipient(e.target.value)} /></label>
        <button type="button" className={BUTTON} disabled={!!busy || !recipient.trim()} onClick={() => void run("test", () => testCompanyMailbox(m.id, recipient.trim(), m.config_version))}>
          {busy === "test" ? "Sending…" : "Send test email"}</button>
        {m.is_active
          ? <button type="button" className={QUIET} disabled={!!busy} onClick={() => void run("disable", () => disableCompanyMailbox(m.id))}>Disable</button>
          : <button type="button" className={BUTTON} disabled={!!busy || !m.verified} title={m.verified ? "" : "Send a test email that arrives first"} onClick={() => void run("activate", () => activateCompanyMailbox(m.id))}>Activate</button>}
        <button type="button" className={QUIET} disabled={!!busy} onClick={onEdit}>Edit</button>
      </div>
      {error && <p className="text-sm text-red-400">{error}</p>}
    </li>
  );
}

function MailboxesTab({ data, reload, recipient }: { data: CompanyEmailOverview; reload: () => Promise<void>; recipient: string }) {
  const [editing, setEditing] = useState<CompanyMailbox | "new" | null>(null);
  const done = async () => { setEditing(null); await reload(); };
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-[var(--trk-text-muted)]">
          Connect the mailboxes your company already has. TruckERP does not create mailboxes. One mailbox can serve every module.
        </p>
        {editing === null && <button type="button" className={BUTTON} onClick={() => setEditing("new")}>Add mailbox</button>}
      </div>
      {editing !== null && <MailboxForm key={editing === "new" ? "new" : `${editing.id}-${editing.config_version}`} mailbox={editing === "new" ? null : editing} onSaved={() => void done()} onCancel={() => setEditing(null)} />}
      {data.mailboxes.length === 0 && editing === null && (
        <p className="rounded-xl border border-dashed border-[var(--trk-border)] p-6 text-center text-sm text-[var(--trk-text-muted)]">
          No mailbox yet. Offers and notices cannot be emailed until you add one, test it, activate it and assign it in Module Mapping.</p>
      )}
      <ul className="space-y-3">
        {data.mailboxes.map((m) => <MailboxRow key={m.id} m={m} defaultRecipient={recipient} onChange={() => void reload()} onEdit={() => setEditing(m)} />)}
      </ul>
    </div>
  );
}

function MappingTab({ data, reload }: { data: CompanyEmailOverview; reload: () => Promise<void> }) {
  const [draft, setDraft] = useState<Record<string, number | null>>(() => Object.fromEntries(data.purposes.map((p) => [p.code, data.mappings[p.code] ?? null])));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const byId = new Map(data.mailboxes.map((m) => [m.id, m]));
  const dirty = data.purposes.some((p) => (draft[p.code] ?? null) !== (data.mappings[p.code] ?? null));

  const save = async () => {
    setBusy(true); setError(null); setSaved(false);
    try { await saveCompanyEmailMappings(draft); await reload(); setSaved(true); } catch (err) { setError(message(err)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-4">
      <p className="text-sm text-[var(--trk-text-muted)]">
        Choose which mailbox each part of TruckERP sends from. Several modules can use the same mailbox. A module with no mailbox cannot send company email; it never falls back to another mailbox or to TruckERP.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <label className="text-sm text-[var(--trk-text)]">Use one mailbox for all modules:{" "}
          <select aria-label="Use one mailbox for all modules" className={`${INPUT} ml-2 inline-block w-auto`} value="" onChange={(e) => {
            if (e.target.value) setDraft(Object.fromEntries(data.purposes.map((p) => [p.code, Number(e.target.value)])));
          }}>
            <option value="">Choose…</option>
            {data.mailboxes.map((m) => <option key={m.id} value={m.id}>{m.sender_email}</option>)}
          </select></label>
      </div>
      <table className="w-full text-sm">
        <thead><tr className="text-left text-xs uppercase tracking-wider text-[var(--trk-text-muted)]"><th className="py-2">Module</th><th>Mailbox</th><th>State</th></tr></thead>
        <tbody>
          {data.purposes.map((p) => {
            const chosen = draft[p.code] ?? null;
            const box = chosen != null ? byId.get(chosen) : undefined;
            return (
              <tr key={p.code} className="border-t border-[var(--trk-border)]">
                <td className="py-2 text-[var(--trk-text)]">{p.label}</td>
                <td className="py-2 pr-3">
                  <select aria-label={`Mailbox for ${p.label}`} className={INPUT} value={chosen ?? ""} onChange={(e) => setDraft((d) => ({ ...d, [p.code]: e.target.value ? Number(e.target.value) : null }))}>
                    <option value="">Not assigned</option>
                    {data.mailboxes.map((m) => <option key={m.id} value={m.id}>{m.sender_email}</option>)}
                  </select></td>
                <td className="py-2 text-xs">
                  {box ? (box.usable ? <span className="text-emerald-300">Can send</span> : <span className="text-amber-200">Cannot send yet: {box.is_active ? "needs a new test" : "mailbox is not active"}</span>)
                       : <span className="text-[var(--trk-text-muted)]">No company email from this module</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className="flex items-center gap-3">
        <button type="button" className={BUTTON} disabled={busy || !dirty} onClick={() => void save()}>{busy ? "Saving…" : "Save mapping"}</button>
        {saved && !dirty && <span className="text-sm text-emerald-300">Saved.</span>}
        {error && <span className="text-sm text-red-400">{error}</span>}
      </div>
    </div>
  );
}

function PermissionsTab({ data }: { data: CompanyEmailOverview }) {
  const [mailboxId, setMailboxId] = useState<number | null>(data.mailboxes[0]?.id ?? null);
  const [people, setPeople] = useState<MailboxAccessPerson[]>([]);
  const [q, setQ] = useState("");
  const [options, setOptions] = useState<{ person_id: number; name: string }[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (mailboxId == null) { setPeople([]); return; }
    try { setPeople(await getMailboxAccess(mailboxId)); setError(null); } catch (err) { setError(message(err)); }
  }, [mailboxId]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (q.trim().length < 2) { setOptions([]); return; }
    const t = setTimeout(() => { searchMailboxPeople(q.trim()).then(setOptions).catch(() => setOptions([])); }, 250);
    return () => clearTimeout(t);
  }, [q]);

  const act = async (fn: () => Promise<void>) => { try { await fn(); await load(); setError(null); } catch (err) { setError(message(err)); } };
  const granted = new Set(people.map((p) => p.person_id));

  if (data.mailboxes.length === 0) return <p className="text-sm text-[var(--trk-text-muted)]">Add a mailbox first.</p>;
  return (
    <div className="space-y-4">
      <p className="text-sm text-[var(--trk-text-muted)]">
        The mailbox belongs to the company. Choose who may send through it: people not listed cannot. Access ends automatically when a person leaves the company. Managing mailboxes (Mailboxes tab) is a separate right from sending. Employees never see the password.
      </p>
      <label className="block space-y-1"><span className={LABEL}>Mailbox</span>
        <select aria-label="Mailbox" className={INPUT} value={mailboxId ?? ""} onChange={(e) => setMailboxId(Number(e.target.value))}>
          {data.mailboxes.map((m) => <option key={m.id} value={m.id}>{m.sender_email}{m.description ? ` · ${m.description}` : ""}</option>)}
        </select></label>
      <div>
        <h3 className="mb-2 text-sm font-semibold text-[var(--trk-text)]">People who can send from this mailbox</h3>
        {people.length === 0 ? <p className="text-sm text-[var(--trk-text-muted)]">Nobody yet. Automated company emails (offers, notices) do not need a person here.</p> : (
          <ul className="divide-y divide-[var(--trk-border)] rounded-xl border border-[var(--trk-border)]">
            {people.map((p) => (
              <li key={p.person_id} className="flex items-center justify-between px-4 py-2 text-sm">
                <span className="text-[var(--trk-text)]">{p.name}</span>
                <button type="button" className={QUIET} onClick={() => void act(() => revokeMailboxAccess(mailboxId!, p.person_id))}>Remove access</button>
              </li>))}
          </ul>)}
      </div>
      <div className="space-y-2">
        <label className="block space-y-1"><span className={LABEL}>Give access to</span>
          <input className={INPUT} aria-label="Search people" value={q} placeholder="Type a name" onChange={(e) => setQ(e.target.value)} /></label>
        {options.filter((o) => !granted.has(o.person_id)).map((o) => (
          <div key={o.person_id} className="flex items-center justify-between rounded-lg border border-[var(--trk-border)] px-3 py-2 text-sm">
            <span className="text-[var(--trk-text)]">{o.name}</span>
            <button type="button" className={BUTTON} onClick={() => void act(async () => { await grantMailboxAccess(mailboxId!, o.person_id); setQ(""); })}>Give access</button>
          </div>))}
      </div>
      {error && <p className="text-sm text-red-400">{error}</p>}
    </div>
  );
}

const TABS = [["mailboxes", "Mailboxes"], ["mapping", "Module Mapping"], ["permissions", "Permissions"]] as const;

/** Company Email Management: the company's own mailboxes, which module sends from which, and who may send. */
export default function AdminCompanyEmailPage() {
  const { me } = useMe();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("mailboxes");
  const [data, setData] = useState<CompanyEmailOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try { setData(await getCompanyEmailOverview()); setError(null); } catch (err) { setError(message(err)); }
  }, []);
  useEffect(() => { void reload(); }, [reload]);

  if (error && !data) return <div className="p-4 text-sm text-red-400">{error}</div>;
  if (!data) return <div className="py-12 text-center text-[var(--trk-text-muted)]">Loading company email...</div>;

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-4">
      <header>
        <h1 className="text-xl font-semibold text-[var(--trk-text)]">Company email</h1>
        <p className="mt-1 text-sm text-[var(--trk-text-muted)]">
          The mailboxes your company sends from: employment offers, compensation notices and other company email. Sign-in codes and password resets always come from TruckERP and are not affected.
        </p>
      </header>
      <nav className="flex gap-2 border-b border-[var(--trk-border)]" aria-label="Company email sections">
        {TABS.map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${tab === id ? "border-amber-500 text-amber-100" : "border-transparent text-[var(--trk-text-muted)]"}`}>{label}</button>))}
      </nav>
      {tab === "mailboxes" && <MailboxesTab data={data} reload={reload} recipient={me?.email ?? ""} />}
      {tab === "mapping" && <MappingTab key={JSON.stringify(data.mappings)} data={data} reload={reload} />}
      {tab === "permissions" && <PermissionsTab data={data} />}
    </div>
  );
}
