import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useLocation, useSearchParams } from "react-router-dom";
import { checkWorkspaceIntakeEmail, requestWorkspaceRecovery, submitWorkspaceIntake, type WorkspaceIntakeEmailCheck } from "../api";

const PACKAGE_CODES = ["FREE_TRIAL", "BASIC", "PRO", "ENTERPRISE"] as const;
const PACKAGE_LABEL: Record<(typeof PACKAGE_CODES)[number], string> = {
  FREE_TRIAL: "Free trial",
  BASIC: "Basic",
  PRO: "Pro",
  ENTERPRISE: "Enterprise",
};

function WorkspaceIntakePage() {
  const nav = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const pkgParam = searchParams.get("package");
  const invalidPackageFromRoute = Boolean(
    (location.state as { invalidPackage?: boolean } | null)?.invalidPackage,
  );
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [email, setEmail] = useState("");
  const [confirmEmail, setConfirmEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [selectedPackage, setSelectedPackage] = useState<(typeof PACKAGE_CODES)[number] | "">("");
  const [busy, setBusy] = useState(false);
  const [resendBusy, setResendBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resendNotice, setResendNotice] = useState<string | null>(null);
  const [ownerCheck, setOwnerCheck] = useState<WorkspaceIntakeEmailCheck | null>(null);
  const [recoverState, setRecoverState] = useState<"idle" | "sending" | "sent">("idle");
  const [checkingEmail, setCheckingEmail] = useState(false);

  const intakeBlocked = ownerCheck != null && ownerCheck.outcome !== "none";

  const initialFromQuery = useMemo(() => {
    if (!pkgParam) return null;
    if (PACKAGE_CODES.includes(pkgParam as (typeof PACKAGE_CODES)[number])) {
      return pkgParam as (typeof PACKAGE_CODES)[number];
    }
    return false;
  }, [pkgParam]);

  useEffect(() => {
    if (initialFromQuery === false) {
      nav("/workspace-intake", { replace: true, state: { invalidPackage: true } });
    } else if (initialFromQuery) {
      setSelectedPackage(initialFromQuery);
    }
  }, [initialFromQuery, nav]);

  // Owner email check (2026-12-14): 500 ms after typing stops OR on field exit, whichever comes first. One request per distinct address
  // (typing, blur and autofill all land here), answers for an address that is no longer in the box are ignored, and Submit waits.
  const emailRef = useRef("");
  const seqRef = useRef(0);
  const askedRef = useRef<string | null>(null);        // the address already checked or being checked
  const timerRef = useRef<number | null>(null);
  const prevNormRef = useRef("");
  const normOf = (v: string) => v.trim().toLowerCase();
  const validEmail = (v: string) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v);

  const runCheck = useCallback(async (norm: string) => {
    if (!validEmail(norm) || askedRef.current === norm) return;      // not an address yet, or already asked: no duplicate request
    askedRef.current = norm;
    const seq = ++seqRef.current;
    setCheckingEmail(true);
    try {
      const res = await checkWorkspaceIntakeEmail(norm);
      if (seq === seqRef.current && emailRef.current === norm) setOwnerCheck(res);   // stale answer (address changed meanwhile): dropped
    } catch {
      if (seq === seqRef.current) askedRef.current = null;           // allow a retry; the submit path checks again
    } finally {
      if (seq === seqRef.current) setCheckingEmail(false);
    }
  }, []);

  useEffect(() => {
    const norm = normOf(email);
    emailRef.current = norm;
    if (norm === prevNormRef.current) return;                         // same address (e.g. only capitals or spaces changed): keep the answer
    prevNormRef.current = norm;
    setOwnerCheck(null);
    setRecoverState("idle");
    if (timerRef.current != null) { window.clearTimeout(timerRef.current); timerRef.current = null; }
    if (askedRef.current !== norm) { askedRef.current = null; seqRef.current++; }   // a different address: any request in flight is now stale
    if (!validEmail(norm)) { setCheckingEmail(false); return; }
    if (askedRef.current === norm) return;
    setCheckingEmail(true);                                           // Submit stays off while the check is pending
    timerRef.current = window.setTimeout(() => { timerRef.current = null; void runCheck(norm); }, 500);
    return () => { if (timerRef.current != null) { window.clearTimeout(timerRef.current); timerRef.current = null; } };
  }, [email, runCheck]);

  /** Field exit: check now (do not wait for the 500 ms). Reads the box itself, so browser autofill that has not reached React state yet is still caught. */
  function checkEmailOnExit(el: HTMLInputElement) {
    if (el.value !== email) setEmail(el.value);
    const norm = normOf(el.value);
    emailRef.current = norm;
    if (timerRef.current != null) { window.clearTimeout(timerRef.current); timerRef.current = null; }
    void runCheck(norm);
  }

  async function onEmailMeVerificationLink() {
    setError(null);
    setRecoverState("sending");
    try { await requestWorkspaceRecovery(email.trim().toLowerCase()); setRecoverState("sent"); }
    catch (err: unknown) { setRecoverState("idle"); setError((err instanceof Error ? err.message : "Could not send the link.").slice(0, 400)); }
  }

  async function sendIntakeLink(): Promise<boolean> {
    if (!selectedPackage) {
      setError("Select a package.");
      return false;
    }
    if (!companyName.trim()) {
      setError("Enter your company name.");
      return false;
    }
    if (email.trim().toLowerCase() !== confirmEmail.trim().toLowerCase()) {
      setError("Email addresses must match.");
      return false;
    }
    const norm = email.trim().toLowerCase();
    const check = await checkWorkspaceIntakeEmail(norm);
    setOwnerCheck(check);
    if (check.outcome !== "none") {
      return false;
    }
    await submitWorkspaceIntake({
      first_name: firstName.trim(),
      last_name: lastName.trim(),
      company_name: companyName.trim(),
      email: email.trim(),
      confirm_email: confirmEmail.trim(),
      phone_number: phone.trim(),
      selected_package_code: selectedPackage,
    });
    return true;
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setResendNotice(null);
    setBusy(true);
    try {
      const ok = await sendIntakeLink();
      if (ok) setDone(true);
    } catch (err: unknown) {
      const status = err instanceof Error ? (err as Error & { status?: number }).status : undefined;
      if (status === 409 && err instanceof Error) {
        try {
          const parsed = JSON.parse(err.message) as { detail?: { outcome?: WorkspaceIntakeEmailCheck["outcome"] } };
          const outcome = parsed.detail?.outcome;
          if (outcome && outcome !== "none") {
            const d = parsed.detail as {
              outcome?: WorkspaceIntakeEmailCheck["outcome"];
              support_email?: string | null;
              support_phone?: string | null;
            };
            setOwnerCheck({
              outcome: d.outcome ?? outcome,
              normalized_email: email.trim().toLowerCase(),
              support_email: d.support_email,
              support_phone: d.support_phone,
            });
            return;
          }
        } catch {
          /* fall through */
        }
      }
      const msg =
        err instanceof Error ? err.message : typeof err === "string" ? err : "Something went wrong.";
      setError(msg.slice(0, 400));
    } finally {
      setBusy(false);
    }
  }

  async function onResendLink() {
    setError(null);
    setResendNotice(null);
    setResendBusy(true);
    try {
      await sendIntakeLink();
      setResendNotice("We sent another link to your email. Check your inbox and spam folder.");
    } catch (err: unknown) {
      const msg =
        err instanceof Error ? err.message : typeof err === "string" ? err : "Could not resend the link.";
      setError(msg.slice(0, 400));
    } finally {
      setResendBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-6 py-12">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/50 p-8 shadow-xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="text-sm font-semibold text-slate-400">TruckERP</div>
            <h1 className="mt-1 text-2xl font-bold tracking-tight">{done ? "Check your email" : "Sign up"}</h1>
          </div>
          <Link to="/" className="text-sm text-slate-400 hover:text-white shrink-0">
            Home
          </Link>
        </div>

        {!done ? (
          <p className="mt-3 text-sm text-slate-400 leading-relaxed">
            Enter your details. We’ll email you a one-time link to continue setup (valid 24 hours).
          </p>
        ) : null}

        {invalidPackageFromRoute ? (
          <div className="mt-4 rounded-xl border border-amber-500/40 bg-amber-950/30 px-3 py-2 text-sm text-amber-100">
            That package link was invalid. Choose a package below.
          </div>
        ) : null}

        {done ? (
          <div className="mt-6 space-y-4 text-sm text-slate-300">
            <p className="leading-relaxed">
              Check your email for a link to proceed with setup. The link is valid for 24 hours. Look in your spam
              folder if you do not see it.
            </p>
            {resendNotice ? (
              <p className="text-emerald-300/90" role="status">
                {resendNotice}
              </p>
            ) : null}
            {error ? (
              <div className="rounded-xl border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-sm text-rose-100">
                {error}
              </div>
            ) : null}
            <button
              type="button"
              onClick={() => void onResendLink()}
              disabled={resendBusy}
              className="inline-block text-left text-indigo-400 hover:text-indigo-300 font-medium disabled:opacity-60"
            >
              {resendBusy ? "Sending…" : "Resend the link"}
            </button>
          </div>
        ) : (
          <form className="mt-6 space-y-4" onSubmit={onSubmit}>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Package</label>
              <select
                required
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                value={selectedPackage}
                onChange={(e) => setSelectedPackage(e.target.value as (typeof PACKAGE_CODES)[number] | "")}
              >
                <option value="" disabled>
                  Select a package
                </option>
                {PACKAGE_CODES.map((c) => (
                  <option key={c} value={c}>
                    {PACKAGE_LABEL[c]} ({c})
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1">First name</label>
                <input
                  required
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  autoComplete="given-name"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1">Last name</label>
                <input
                  required
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  autoComplete="family-name"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Company name</label>
              <input
                required
                maxLength={200}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                autoComplete="organization"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Email</label>
              <input
                required
                type="email"
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                onBlur={(e) => checkEmailOnExit(e.currentTarget)}
                onInput={(e) => setEmail((e.target as HTMLInputElement).value)}
                aria-describedby={intakeBlocked ? "workspace-owner-notice" : undefined}
              />
              {checkingEmail ? <p className="mt-1 text-xs text-slate-500">Checking…</p> : null}
            </div>

            {intakeBlocked && ownerCheck ? (
              <div
                id="workspace-owner-notice"
                className="rounded-xl border border-indigo-500/40 bg-indigo-950/40 px-3 py-3 text-sm text-slate-100 space-y-2"
                role="alert"
                data-testid="returning-owner-notice"
              >
                <p className="font-medium">Welcome back to TruckERP</p>
                {(ownerCheck?.companies ?? []).length > 0 ? (
                  <ul className="space-y-2" data-testid="returning-companies">
                    {(ownerCheck?.companies ?? []).map((c, i) => (
                      <li key={`${c.company}-${i}`} className="rounded-lg border border-slate-700 bg-slate-950/60 px-3 py-2" data-testid="returning-company">
                        <div className="flex items-center justify-between gap-3">
                          <div className="min-w-0">
                            <p className="truncate text-sm font-semibold text-white">{c.company}</p>
                            <p className="text-xs text-slate-300" data-testid="returning-company-status">Status: {c.general_status}</p>
                          </div>
                          {c.sign_in_url ? (
                            <a
                              href={`${c.sign_in_url}${c.sign_in_url.includes("?") ? "&" : "?"}email=${encodeURIComponent(ownerCheck?.normalized_email ?? "")}`}
                              className="shrink-0 rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:opacity-95"
                              data-testid="returning-sign-in"
                            >
                              Sign in
                            </a>
                          ) : null}
                        </div>
                        {c.note ? <p className="mt-1 text-xs text-slate-400">{c.note}</p> : null}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-slate-300 text-xs leading-relaxed">You may already have a company workspace associated with this email.</p>
                )}
                <p className="text-slate-400 text-xs leading-relaxed">
                  Sign in to continue. Prefer to verify your email first? You can also get a verification link by email.
                </p>
                {recoverState === "sent" ? (
                  <p className="text-emerald-300 text-xs" data-testid="recovery-sent">
                    If this email is linked to a TruckERP company, we sent a verification link to it. It expires in 30 minutes. Check your inbox and spam folder.
                  </p>
                ) : (
                  <button
                    type="button"
                    onClick={() => void onEmailMeVerificationLink()}
                    disabled={recoverState === "sending"}
                    className="mt-1 rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:opacity-95 disabled:opacity-60"
                  >
                    {recoverState === "sending" ? "Sending…" : "Email me a verification link (optional)"}
                  </button>
                )}
              </div>
            ) : null}
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Confirm email</label>
              <input
                required
                type="email"
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                value={confirmEmail}
                onChange={(e) => setConfirmEmail(e.target.value)}
                autoComplete="email"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Phone</label>
              <input
                required
                type="tel"
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                autoComplete="tel"
              />
            </div>

            {error ? (
              <div className="rounded-xl border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-sm text-rose-100">
                {error}
              </div>
            ) : null}

            <button
              type="submit"
              disabled={busy || intakeBlocked || checkingEmail}
              className="w-full rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 py-3 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-60"
            >
              {busy ? "Sending…" : checkingEmail ? "Checking email…" : intakeBlocked ? "Verify your email above to continue" : "Email me the link"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

export default WorkspaceIntakePage;
