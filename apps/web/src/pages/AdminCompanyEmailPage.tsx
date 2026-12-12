import { useEffect, useState } from "react";
import { getCompanyEmail, saveCompanyEmail, testCompanyEmail, type CompanyEmail } from "../api";
import { useMe } from "../hooks/useMe";

const INPUT =
  "w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-2 text-sm text-[var(--trk-text)] focus:border-amber-500/50 focus:outline-none";
const LABEL = "block text-xs font-medium uppercase tracking-wider text-[var(--trk-text-muted)]";
const BUTTON =
  "rounded-lg border border-amber-500/70 bg-amber-500/15 px-4 py-2 text-sm font-semibold text-amber-100 disabled:cursor-not-allowed disabled:opacity-50";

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

const ENCRYPTION_DEFAULT_PORT: Record<string, number> = { starttls: 587, ssl: 465, none: 25 };

/** Company email: the company's own mailbox for offers, compensation notices and other company mail. */
export default function AdminCompanyEmailPage() {
  const { me } = useMe();
  const [loading, setLoading] = useState(true);
  const [saved, setSaved] = useState<CompanyEmail | null>(null);
  const [senderName, setSenderName] = useState("");
  const [senderEmail, setSenderEmail] = useState("");
  const [host, setHost] = useState("");
  const [port, setPort] = useState("587");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [encryption, setEncryption] = useState("starttls");
  const [recipient, setRecipient] = useState("");
  const [busy, setBusy] = useState<"save" | "test" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = (row: CompanyEmail | null) => {
    setSaved(row);
    if (!row) return;
    setSenderName(row.sender_name ?? "");
    setSenderEmail(row.sender_email);
    setHost(row.smtp_host);
    setPort(String(row.smtp_port));
    setUsername(row.smtp_username);
    setEncryption(row.encryption);
    setPassword("");
  };

  useEffect(() => {
    getCompanyEmail()
      .then(load)
      .catch((err) => setError(message(err)))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!recipient && me?.email) setRecipient(me.email);
  }, [me?.email, recipient]);

  const dirty =
    !saved ||
    password !== "" ||
    senderName.trim() !== (saved.sender_name ?? "") ||
    senderEmail.trim() !== saved.sender_email ||
    host.trim() !== saved.smtp_host ||
    port !== String(saved.smtp_port) ||
    username.trim() !== saved.smtp_username ||
    encryption !== saved.encryption;
  const canSave = !busy && !!senderEmail.trim() && !!host.trim() && !!username.trim() && !!port && (saved?.has_password || !!password);

  const save = async () => {
    setBusy("save");
    setError(null);
    try {
      load(
        await saveCompanyEmail({
          sender_name: senderName.trim() || null,
          sender_email: senderEmail.trim(),
          smtp_host: host.trim(),
          smtp_port: Number(port),
          smtp_username: username.trim(),
          encryption,
          smtp_password: password || null,
        }),
      );
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(null);
    }
  };

  const test = async () => {
    setBusy("test");
    setError(null);
    try {
      load(await testCompanyEmail(recipient.trim()));
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(null);
    }
  };

  if (loading) return <div className="py-12 text-center text-[var(--trk-text-muted)]">Loading company email...</div>;

  const status = saved?.status ?? "NOT_SET";
  const badge =
    status === "READY"
      ? { text: "Ready: company emails are sent from this mailbox", cls: "border-emerald-500/60 text-emerald-300" }
      : status === "FAILED"
        ? { text: "Test failed: company emails are not being sent", cls: "border-red-500/60 text-red-300" }
        : status === "NOT_TESTED"
          ? { text: "Saved, not tested yet: run the test below", cls: "border-amber-500/60 text-amber-200" }
          : { text: "Not set up: offers and notices cannot be emailed yet", cls: "border-[var(--trk-border)] text-[var(--trk-text-muted)]" };

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-4">
      <header>
        <h1 className="text-xl font-semibold text-[var(--trk-text)]">Company email</h1>
        <p className="mt-1 text-sm text-[var(--trk-text-muted)]">
          The mailbox your company sends from: employment offers, compensation notices and other company email. Sign-in codes and
          password resets are not affected; they always come from TruckERP.
        </p>
        <p className={`mt-3 inline-block rounded-full border px-3 py-1 text-xs font-medium ${badge.cls}`}>{badge.text}</p>
      </header>

      <section className="space-y-4 rounded-xl border border-[var(--trk-border)] p-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="space-y-1">
            <span className={LABEL}>Sender name</span>
            <input className={INPUT} value={senderName} maxLength={255} placeholder="Your company name" onChange={(e) => setSenderName(e.target.value)} />
          </label>
          <label className="space-y-1">
            <span className={LABEL}>Sender email address</span>
            <input className={INPUT} type="email" value={senderEmail} placeholder="hr@yourcompany.com" onChange={(e) => setSenderEmail(e.target.value)} />
          </label>
          <label className="space-y-1">
            <span className={LABEL}>SMTP server</span>
            <input className={INPUT} value={host} placeholder="smtp.yourprovider.com" onChange={(e) => setHost(e.target.value)} />
          </label>
          <div className="grid grid-cols-2 gap-4">
            <label className="space-y-1">
              <span className={LABEL}>Encryption</span>
              <select
                className={INPUT}
                value={encryption}
                onChange={(e) => {
                  setEncryption(e.target.value);
                  setPort(String(ENCRYPTION_DEFAULT_PORT[e.target.value] ?? 587));
                }}
              >
                <option value="starttls">STARTTLS</option>
                <option value="ssl">SSL/TLS</option>
                <option value="none">None</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className={LABEL}>Port</span>
              <input className={INPUT} inputMode="numeric" value={port} onChange={(e) => setPort(e.target.value.replace(/\D/g, ""))} />
            </label>
          </div>
          <label className="space-y-1">
            <span className={LABEL}>SMTP username</span>
            <input className={INPUT} value={username} autoComplete="off" placeholder="Usually the email address" onChange={(e) => setUsername(e.target.value)} />
          </label>
          <label className="space-y-1">
            <span className={LABEL}>SMTP password</span>
            <input
              className={INPUT}
              type="password"
              value={password}
              autoComplete="new-password"
              placeholder={saved?.has_password ? "Saved. Leave empty to keep it" : "Mailbox password"}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className={BUTTON} disabled={!canSave || !dirty} onClick={() => void save()}>
            {busy === "save" ? "Saving…" : "Save"}
          </button>
          {saved && dirty && <span className="text-xs text-[var(--trk-text-muted)]">Unsaved changes. Save before testing.</span>}
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-[var(--trk-border)] p-4">
        <h2 className="text-sm font-semibold text-[var(--trk-text)]">Test</h2>
        <p className="text-sm text-[var(--trk-text-muted)]">
          Sends a real message from this mailbox. When it arrives, the mailbox is ready. Changing any setting or the password means testing again.
        </p>
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-[16rem] flex-1 space-y-1">
            <span className={LABEL}>Send the test to</span>
            <input className={INPUT} type="email" value={recipient} onChange={(e) => setRecipient(e.target.value)} />
          </label>
          <button type="button" className={BUTTON} disabled={!saved || dirty || !!busy || !recipient.trim()} onClick={() => void test()}>
            {busy === "test" ? "Sending…" : "Send test email"}
          </button>
        </div>
        {saved?.last_tested_at && (
          <p className="text-xs text-[var(--trk-text-muted)]">
            Last test {new Date(saved.last_tested_at).toLocaleString()} to {saved.last_test_recipient}:{" "}
            {saved.status === "READY" ? "passed" : "failed"}
          </p>
        )}
        {saved?.last_test_error && <p className="text-sm text-red-400">{saved.last_test_error}</p>}
      </section>

      {error && <p className="text-sm text-red-400">{error}</p>}
    </div>
  );
}
