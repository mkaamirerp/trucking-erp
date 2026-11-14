import { useCallback, useState } from "react";
import { platformAdminJson, PlatformAdminHttpError, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "./PlatformShellLayout";

type Out = { email_norm: string; streak_before: number; cleared: { platform_admin_login_fail_streaks: { rows_deleted: number } } };

/** Clears a platform admin's failed-password streak (no tenant involved). */
export default function PlatformAdminUnlockForm() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Out | null>(null);

  const submit = useCallback(async () => {
    setError(null);
    setResult(null);
    setBusy(true);
    try {
      setResult(
        await platformAdminJson<Out>("/platform/testing/unlock-platform-admin", {
          method: "POST",
          body: JSON.stringify({ email: email.trim() }),
        }),
      );
    } catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) {
        signalPlatformAdminUnauthorized();
        return;
      }
      setError(e instanceof PlatformAdminHttpError ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }, [email]);

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-4 space-y-3">
      <h2 className="text-sm font-medium text-white">Platform admin account</h2>
      <p className="text-xs text-slate-400">Clears the failed-password streak so the extra verification step stops. Locks also expire on their own after 1 hour.</p>
      <div className="flex gap-2">
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="admin@example.com"
          className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-sm text-slate-100"
        />
        <button
          type="button"
          disabled={busy || !email.trim()}
          onClick={() => void submit()}
          className="rounded bg-slate-700 px-3 py-1.5 text-sm text-white hover:bg-slate-600 disabled:opacity-50"
        >
          {busy ? "Working…" : "Unlock"}
        </button>
      </div>
      {error ? <p className="text-sm text-red-400">{error}</p> : null}
      {result ? (
        <p className="text-sm text-emerald-300">
          Cleared {result.cleared.platform_admin_login_fail_streaks.rows_deleted} streak row(s) for {result.email_norm} (streak was {result.streak_before}).
        </p>
      ) : null}
    </div>
  );
}
