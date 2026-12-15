import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { PLATFORM } from "../routes";
import {
  platformAdminLogout,
  platformAdminMe,
  registerReverifyHost,
  setPlatformAdminSignedIn,
  type PlatformAdminMe,
} from "../lib/platformAdminFetch";
import PlatformSignIn from "./PlatformSignIn";
import PlatformChangePassword from "./PlatformChangePassword";

export default function PlatformShellLayout() {
  const { pathname } = useLocation();
  const [session, setSession] = useState<"loading" | "in" | "out">("loading");
  const [me, setMe] = useState<PlatformAdminMe | null>(null);

  const applyMe = useCallback((m: PlatformAdminMe | null) => {
    setMe(m);
    setPlatformAdminSignedIn(m !== null);
    setSession(m ? "in" : "out");
  }, []);

  useEffect(() => {
    void platformAdminMe().then(applyMe);
  }, [applyMe]);

  useEffect(() => {
    const onUnauthorized = () => applyMe(null);
    window.addEventListener("platform-admin-unauthorized", onUnauthorized);
    return () => window.removeEventListener("platform-admin-unauthorized", onUnauthorized);
  }, [applyMe]);

  // Re-confirm in place: a price or grant change needs a sign-in under 15 minutes old. The page underneath keeps its form.
  const [reverify, setReverify] = useState<{ done: (ok: boolean) => void } | null>(null);
  useEffect(() => {
    const unregister = registerReverifyHost();
    const onAsk = (e: Event) => setReverify((e as CustomEvent<{ done: (ok: boolean) => void }>).detail);
    window.addEventListener("platform-admin-reverify", onAsk);
    return () => { window.removeEventListener("platform-admin-reverify", onAsk); unregister(); };
  }, []);
  const finishReverify = (ok: boolean) => { reverify?.done(ok); setReverify(null); };

  const signOut = useCallback(async () => {
    await platformAdminLogout();
    applyMe(null);
  }, [applyMe]);

  if (session === "loading") {
    return <div className="min-h-screen bg-slate-950 px-4 py-12 text-sm text-slate-400">Loading…</div>;
  }
  if (session === "out") {
    return <PlatformSignIn onSignedIn={applyMe} />;
  }
  if (me?.must_change_password) {
    return <PlatformChangePassword email={me.email} onChanged={applyMe} onSignOut={() => void signOut()} />;
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80">
        <div className="max-w-6xl mx-auto px-4 py-3">
          <div className="flex flex-wrap items-center gap-4 justify-between">
            <Link to={PLATFORM.HOME} className="text-white font-semibold tracking-tight hover:text-slate-200 shrink-0">
              Platform
            </Link>
            <div className="flex items-center gap-3 text-xs">
              <span className="text-slate-400">{me?.email}</span>
              <button
                type="button"
                onClick={() => void signOut()}
                className="rounded border border-slate-600 px-2 py-1 text-slate-300 hover:bg-slate-800"
              >
                Sign out
              </button>
            </div>
          </div>

          <nav
            className="mt-3 flex flex-wrap gap-x-1 gap-y-1 border-t border-slate-800/80 pt-3 text-sm"
            aria-label="Platform navigation"
          >
            <NavLink
              to={PLATFORM.HOME}
              end
              className={({ isActive }) =>
                `rounded px-2.5 py-1.5 ${isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
              }
            >
              Home
            </NavLink>
            <NavLink
              to={PLATFORM.TENANTS}
              className={() =>
                `rounded px-2.5 py-1.5 ${
                  pathname === PLATFORM.TENANTS || pathname.startsWith(`${PLATFORM.TENANTS}/`)
                    ? "bg-slate-800 text-white"
                    : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                }`
              }
            >
              Tenants
            </NavLink>
            <NavLink
              to={PLATFORM.CATALOGUE}
              className={({ isActive }) =>
                `rounded px-2.5 py-1.5 ${isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
              }
            >
              Prices and trial
            </NavLink>
            <NavLink
              to={PLATFORM.BILLING}
              className={({ isActive }) =>
                `rounded px-2.5 py-1.5 ${isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
              }
            >
              Billing
            </NavLink>
            <NavLink
              to={PLATFORM.GLOBAL_BOOKING_BROKERS}
              className={({ isActive }) =>
                `rounded px-2.5 py-1.5 ${isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
              }
            >
              Global booking brokers
            </NavLink>
            <NavLink
              to={PLATFORM.LOGIN_FAILURES}
              className={({ isActive }) =>
                `rounded px-2.5 py-1.5 ${isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
              }
            >
              Login failures
            </NavLink>
            <NavLink
              to={PLATFORM.TESTING_UNLOCK_LOGIN}
              className={({ isActive }) =>
                `rounded px-2.5 py-1.5 ${isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
              }
            >
              Unlock login
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-6">
        <Outlet />
      </main>

      {reverify && (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-950/80" role="dialog" aria-modal="true" data-testid="reverify-dialog">
          <div className="mx-auto max-w-md px-4 pt-10">
            <p className="mb-3 rounded border border-amber-500/40 bg-amber-950/40 px-3 py-2 text-sm text-amber-100">
              Please confirm it is you. Your last sign-in was more than 15 minutes ago. Sign in again below with the emailed code; your work on this
              page is kept and the change is saved straight after.
            </p>
            <PlatformSignIn onSignedIn={(m) => { applyMe(m); finishReverify(true); }} />
            <button type="button" onClick={() => finishReverify(false)} className="mt-3 w-full rounded border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800">
              Cancel (keep working without saving)
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

/** Call when catching PlatformAdminUnauthorizedError: the session expired, so the shell returns to sign-in. */
export function signalPlatformAdminUnauthorized(): void {
  window.dispatchEvent(new Event("platform-admin-unauthorized"));
}
