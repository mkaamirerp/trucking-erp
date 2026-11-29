import { useCallback, useEffect, useRef, useState } from "react";
import { loadTurnstileScript } from "../lib/turnstile";
import {
  platformAdminLogin,
  platformAdminResendCode,
  platformAdminVerifyCode,
  type PlatformAdminMe,
} from "../lib/platformAdminFetch";

type Props = { onSignedIn: (me: PlatformAdminMe) => void };

const inputCls = "mt-1 w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-slate-100";
const btnCls = "w-full rounded bg-slate-700 px-3 py-2 text-white hover:bg-slate-600 disabled:opacity-50";

/** Two-step platform admin sign-in: email + password, then the 6-digit code emailed every time. */
export default function PlatformSignIn({ onSignedIn }: Props) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeId, setChallengeId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [siteKey, setSiteKey] = useState<string | null>(null);
  const [turnstileToken, setTurnstileToken] = useState<string | null>(null);
  const widgetHost = useRef<HTMLDivElement>(null);
  const widgetId = useRef<string | null>(null);

  useEffect(() => {
    if (!siteKey || !widgetHost.current) return;
    let cancelled = false;
    void loadTurnstileScript()
      .then(() => {
        if (cancelled || !widgetHost.current || !window.turnstile || widgetId.current) return;
        widgetId.current = window.turnstile.render(widgetHost.current, {
          sitekey: siteKey,
          callback: (t) => setTurnstileToken(t),
          "expired-callback": () => setTurnstileToken(null),
          "error-callback": () => setTurnstileToken(null),
        });
      })
      .catch(() => setError("Could not load the verification widget."));
    return () => {
      cancelled = true;
    };
  }, [siteKey]);

  const startOver = useCallback((message?: string) => {
    setChallengeId(null);
    setCode("");
    setPassword("");
    setNotice(null);
    setError(message ?? null);
  }, []);

  const submitPassword = useCallback(async () => {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const r = await platformAdminLogin(email.trim(), password, turnstileToken);
      if (turnstileToken && widgetId.current && window.turnstile) {
        window.turnstile.reset(widgetId.current);
        setTurnstileToken(null);
      }
      if (!r.ok) {
        if (r.turnstileSiteKey) setSiteKey(r.turnstileSiteKey);
        setError(r.message);
        return;
      }
      setPassword("");
      setChallengeId(r.challengeId);
      setNotice("We emailed a 6-digit code to this address. It expires in 10 minutes.");
    } finally {
      setBusy(false);
    }
  }, [email, password, turnstileToken]);

  const submitCode = useCallback(async () => {
    if (!challengeId) return;
    setError(null);
    setBusy(true);
    try {
      const r = await platformAdminVerifyCode(challengeId, code.trim());
      if (r.ok) {
        onSignedIn(r.me);
        return;
      }
      if (r.restart) {
        startOver(r.message);
        return;
      }
      setCode("");
      setError(r.message);
    } finally {
      setBusy(false);
    }
  }, [challengeId, code, onSignedIn, startOver]);

  const resend = useCallback(async () => {
    if (!challengeId) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const r = await platformAdminResendCode(challengeId);
      if (!r.ok) {
        setError(r.message);
        return;
      }
      setChallengeId(r.challengeId);
      setCode("");
      setNotice("A new code was sent. Older codes no longer work.");
    } finally {
      setBusy(false);
    }
  }, [challengeId]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 px-4 py-12">
      {challengeId ? (
        <form
          className="max-w-sm mx-auto rounded-lg border border-slate-800 bg-slate-900/60 p-6 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void submitCode();
          }}
        >
          <h1 className="text-lg font-semibold text-white">Enter your code</h1>
          {notice ? <p className="text-sm text-slate-400">{notice}</p> : null}
          <label className="block text-sm text-slate-400">
            6-digit code
            <input
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              required
              autoFocus
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              className={`${inputCls} tracking-widest`}
            />
          </label>
          {error ? <p className="text-sm text-red-400">{error}</p> : null}
          <button type="submit" disabled={busy || code.length !== 6} className={btnCls}>
            {busy ? "Checking…" : "Verify and sign in"}
          </button>
          <div className="flex justify-between text-xs">
            <button type="button" disabled={busy} onClick={() => void resend()} className="text-sky-400 hover:underline disabled:opacity-50">
              Resend code
            </button>
            <button type="button" onClick={() => startOver()} className="text-slate-400 hover:underline">
              Start over
            </button>
          </div>
        </form>
      ) : (
        <form
          className="max-w-sm mx-auto rounded-lg border border-slate-800 bg-slate-900/60 p-6 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void submitPassword();
          }}
        >
          <h1 className="text-lg font-semibold text-white">Platform sign in</h1>
          <label className="block text-sm text-slate-400">
            Email
            <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls} />
          </label>
          <label className="block text-sm text-slate-400">
            Password
            <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} className={inputCls} />
          </label>
          {siteKey ? <div ref={widgetHost} /> : null}
          {error ? <p className="text-sm text-red-400">{error}</p> : null}
          <button type="submit" disabled={busy || (Boolean(siteKey) && !turnstileToken)} className={btnCls}>
            {busy ? "Signing in…" : "Continue"}
          </button>
        </form>
      )}
    </div>
  );
}
