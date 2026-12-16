import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  getWhatsAppConnection, listWhatsAppMessages, saveWhatsAppConnection, sendWhatsAppTest, subscribeWhatsApp,
  type WhatsAppConnection, type WhatsAppConnectionInput, type WhatsAppEntry,
} from "../api";
import { errorText } from "../components/fleet/errorText";

const EMPTY: WhatsAppConnectionInput = { phone_number_id: "", waba_id: "", test_recipient: "", access_token: "", app_secret: "", api_version: "" };
const FIELDS: { key: keyof WhatsAppConnectionInput; label: string; secret?: boolean }[] = [
  { key: "phone_number_id", label: "Phone number ID" },
  { key: "waba_id", label: "WhatsApp Business Account ID" },
  { key: "test_recipient", label: "Test recipient number (with country code)" },
  { key: "access_token", label: "Access token", secret: true },
  { key: "app_secret", label: "App secret", secret: true },
  { key: "api_version", label: "API version (blank = v23.0)" },
];

/** Demo-only test of the WhatsApp connection. Secrets are typed here, stored server-side and never shown again. */
export default function WhatsAppTestPage() {
  const [conn, setConn] = useState<WhatsAppConnection | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [items, setItems] = useState<WhatsAppEntry[]>([]);
  const [msg, setMsg] = useState<{ bad: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const show = (c: WhatsAppConnection) => {
    setConn(c);
    setForm({ ...EMPTY, phone_number_id: c.phone_number_id ?? "", waba_id: c.waba_id ?? "", test_recipient: c.test_recipient ?? "", api_version: c.api_version ?? "" });
  };
  const refresh = useCallback(() => listWhatsAppMessages().then(setItems).catch(() => {}), []);

  useEffect(() => {
    getWhatsAppConnection().then(show).catch((e) => setMsg({ bad: true, text: errorText(e, "Could not load the WhatsApp connection.") }));
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const run = async (work: () => Promise<unknown>, done: string) => {
    setBusy(true); setMsg(null);
    try { await work(); setMsg({ bad: false, text: done }); }
    catch (e) { setMsg({ bad: true, text: errorText(e, "That did not work.") }); }
    finally { setBusy(false); void refresh(); }
  };
  const save = (e: FormEvent) => { e.preventDefault(); void run(async () => show(await saveWhatsAppConnection(form)), "Saved."); };

  return (
    <div style={{ maxWidth: 760, display: "grid", gap: 20 }}>
      <div>
        <h1>WhatsApp test</h1>
        <p>Demo only. Messages go to one test number and nothing else in TruckERP changes.</p>
      </div>
      {msg && <div role={msg.bad ? "alert" : "status"} style={{ color: msg.bad ? "#f87171" : "#34d399" }}>{msg.text}</div>}

      <form onSubmit={save} style={{ display: "grid", gap: 10 }} autoComplete="off">
        <h2>1. Connection</h2>
        {FIELDS.map((f) => (
          <label key={f.key} style={{ display: "grid", gap: 4 }}>
            {f.label}
            <input
              type={f.secret ? "password" : "text"} autoComplete={f.secret ? "new-password" : "off"} value={form[f.key]}
              placeholder={f.secret && conn?.configured ? "Saved. Leave blank to keep it." : ""}
              onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}
            />
          </label>
        ))}
        <div><button type="submit" disabled={busy}>Save connection</button></div>
      </form>

      {conn?.configured && (
        <section style={{ display: "grid", gap: 8 }}>
          <h2>2. Webhook (paste into Meta)</h2>
          <div>Callback URL: <code>{conn.webhook_url}</code></div>
          <div>Verify token: <code>{conn.verify_token}</code></div>
          <div>{conn.webhook_verified_at ? "Meta has verified this webhook." : "Meta has not verified it yet."} Subscribe to the “messages” field in Meta.</div>
          <div><button type="button" disabled={busy} onClick={() => void run(subscribeWhatsApp, "The app is subscribed to your WhatsApp account.")}>Subscribe app to account</button></div>
          <h2>3. Test</h2>
          <div><button type="button" disabled={busy} onClick={() => void run(sendWhatsAppTest, "Sent to Meta. Watch the status below.")}>Send test message</button></div>
        </section>
      )}

      <section>
        <h2>History</h2>
        {items.length === 0 ? <p>No messages yet.</p> : (
          <table style={{ width: "100%" }}>
            <thead><tr><th>When</th><th>Direction</th><th>Number</th><th>Message</th><th>Status</th></tr></thead>
            <tbody>
              {items.map((m) => (
                <tr key={m.id}>
                  <td>{new Date(m.at).toLocaleString()}</td>
                  <td>{m.direction === "in" ? "Reply" : "Sent"}</td>
                  <td>{m.number}</td>
                  <td>{m.body ?? `(${m.type})`}</td>
                  <td>{m.status}{m.error ? `: ${m.error}` : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
