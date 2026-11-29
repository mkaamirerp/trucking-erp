import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useLocation, useSearchParams } from "react-router-dom";
import { checkWorkspaceIntakeEmail, submitWorkspaceIntake, type WorkspaceIntakeEmailCheck } from "../api";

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
  const [activeSignInEmailed, setActiveSignInEmailed] = useState(false);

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

  useEffect(() => {
    setOwnerCheck(null);
    setActiveSignInEmailed(false);
  }, [email]);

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
    setActiveSignInEmailed(false);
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
            if (outcome === "active") {
              setActiveSignInEmailed(true);
            }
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
                aria-describedby={intakeBlocked ? "workspace-owner-notice" : undefined}
              />
            </div>

            {intakeBlocked && ownerCheck ? (
              <div
                id="workspace-owner-notice"
                className="rounded-xl border border-indigo-500/40 bg-indigo-950/40 px-3 py-3 text-sm text-slate-100 space-y-2"
                role="alert"
              >
                {ownerCheck.outcome === "active" ? (
                  <>
                    <p className="font-medium">This email already has a TruckERP workspace.</p>
                    <p className="text-slate-300 text-xs leading-relaxed">
                      {activeSignInEmailed
                        ? "We've emailed you the sign-in link. Sign in on your company web address, not truckerp.me."
                        : "Submit this form to receive your sign-in link by email. Company sign-in is not available on truckerp.me."}
                    </p>
                  </>
                ) : ownerCheck.outcome === "suspended" ? (
                  <>
                    <p className="font-medium">Your company account is suspended.</p>
                    <p className="text-slate-300 text-xs leading-relaxed">
                      Contact TruckERP support to restore access. Use the email address on this form so we can verify
                      ownership.
                    </p>
                    <p className="text-slate-200 text-xs mt-2 space-y-1">
                      {ownerCheck.support_email ? (
                        <span className="block">
                          Email:{" "}
                          <a
                            href={`mailto:${ownerCheck.support_email}`}
                            className="text-indigo-400 hover:text-indigo-300"
                          >
                            {ownerCheck.support_email}
                          </a>
                        </span>
                      ) : null}
                      {ownerCheck.support_phone ? (
                        <span className="block">Phone: {ownerCheck.support_phone}</span>
                      ) : null}
                    </p>
                  </>
                ) : (
                  <>
                    <p className="font-medium">This company account is closed.</p>
                    <p className="text-slate-300 text-xs leading-relaxed">
                      Your data is retained per policy. Reactivation will be available from the platform console soon;
                      for now, contact support if you need access restored.
                    </p>
                    <button
                      type="button"
                      disabled
                      title="Reactivation will be wired from the platform console in a later release."
                      className="mt-3 rounded-lg border border-slate-600 bg-slate-800/80 px-3 py-2 text-xs font-semibold text-slate-400 cursor-not-allowed"
                    >
                      Reactivate company (coming soon)
                    </button>
                    {ownerCheck.support_email ? (
                      <p className="text-xs text-slate-400 mt-2">
                        Questions?{" "}
                        <a
                          href={`mailto:${ownerCheck.support_email}`}
                          className="text-indigo-400 hover:text-indigo-300"
                        >
                          {ownerCheck.support_email}
                        </a>
                      </p>
                    ) : null}
                  </>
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
              disabled={busy || intakeBlocked}
              className="w-full rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 py-3 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-60"
            >
              {busy ? "Sending…" : intakeBlocked ? "Cannot request a new workspace" : "Email me the link"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

export default WorkspaceIntakePage;
