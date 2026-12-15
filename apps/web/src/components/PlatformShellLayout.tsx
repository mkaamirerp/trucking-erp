import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { PLATFORM } from "../routes";
import {
  platformAdminLogout,
  platformAdminMe,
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
                `rounded px-2.5 py-1.5 ${isActive && !pathname.startsWith(PLATFORM.CATALOGUE) ? "bg-slate-800 text-white" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"}`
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
    </div>
  );
}

/** Call when catching PlatformAdminUnauthorizedError: the session expired, so the shell returns to sign-in. */
export function signalPlatformAdminUnauthorized(): void {
  window.dispatchEvent(new Event("platform-admin-unauthorized"));
}
