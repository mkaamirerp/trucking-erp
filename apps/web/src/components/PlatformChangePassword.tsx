import { useState } from "react";
import { platformAdminChangePassword, type PlatformAdminMe } from "../lib/platformAdminFetch";

const inputCls = "mt-1 w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-slate-100";

/** Shown instead of the console while an admin still has a temporary password (must_change_password). */
export default function PlatformChangePassword({ email, onChanged, onSignOut }: {
  email: string; onChanged: (me: PlatformAdminMe) => void; onSignOut: () => void;
}) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (next.length < 12) return setError("The new password must be at least 12 characters.");
    if (next !== again) return setError("The two new passwords do not match.");
    setBusy(true);
    const r = await platformAdminChangePassword(current, next);
    setBusy(false);
    if (r.ok) onChanged(r.me); else setError(r.message);
  };

  return (
    <div className="min-h-screen bg-slate-950 px-4 py-12 text-slate-100">
      <form onSubmit={(e) => void submit(e)} className="mx-auto max-w-sm space-y-3 rounded-lg border border-slate-800 bg-slate-900/60 p-6" data-testid="platform-change-password">
        <h1 className="text-lg font-semibold text-white">Choose a new password</h1>
        <p className="text-sm text-slate-400">{email} is using a temporary password. Set your own before using the console.</p>
        <label className="block text-sm">Current (temporary) password
          <input className={inputCls} type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} aria-label="Current password" />
        </label>
        <label className="block text-sm">New password (12 or more characters)
          <input className={inputCls} type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} aria-label="New password" />
        </label>
        <label className="block text-sm">New password again
          <input className={inputCls} type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} aria-label="New password again" />
        </label>
        {error && <p className="text-sm text-red-400" role="alert">{error}</p>}
        <button type="submit" disabled={busy || !current || !next} className="w-full rounded bg-slate-700 px-3 py-2 text-white hover:bg-slate-600 disabled:opacity-50">Save new password</button>
        <button type="button" onClick={onSignOut} className="w-full text-sm text-slate-400 hover:text-slate-200">Sign out</button>
      </form>
    </div>
  );
}
