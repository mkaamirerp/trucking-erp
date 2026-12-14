import { useEffect, useMemo, useRef, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import {
  checkSlugAvailability,
  checkSignupEmailAvailability,
  checkSignupPhoneAvailability,
  signup,
  verifyOtp,
  resendOtp,
  getSignupStatus,
  resumeSignup,
  getSignupDraft,
  changeSignupSlug,
  retryProvisioning,
  cancelSignup,
  consumeWorkspaceIntakeToken,
  getWorkspaceIntakeSession,
} from "../api";
import { useAuth } from "../contexts/AuthContext";
import { getTenantSlugFromHost } from "../tenant";
import { COUNTRIES } from "../data/countries";
import { detectCountryByIp, postalRule } from "../utils/addressCountry";
import {
  getPasswordValidation,
  checkHaveIBeenPwned,
  PASSWORD_MIN_LENGTH,
  PASSWORD_MAX_LENGTH,
} from "../utils/passwordValidation";

type SlugState =
  | { status: "idle" }
  | { status: "checking" }
  | { status: "ok"; suggestions?: string[] }
  | { status: "bad"; message: string; suggestions?: string[] };

type FieldAvailabilityState =
  | { status: "idle" }
  | { status: "checking" }
  | { status: "ok" }
  | { status: "bad"; message: string }
  /** Email already in platform_users — public signup cannot create a second account; use sign-in + Create workspace. */
  | { status: "taken"; message: string };

function slugify(raw: string) {
  return raw
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9-]/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-+/, "")
    .replace(/-+$/, "")
    .slice(0, 63);
}

function isValidEmailFormat(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test((value || "").trim());
}

function isValidPhone(value: string): boolean {
  const digits = (value || "").replace(/\D/g, "");
  return digits.length >= 7 && digits.length <= 15;
}

// Mirrors SignupRequest: CA/US numbers without a leading "+" need 10 digits (or 11 starting with 1).
function phoneProblem(value: string, country: string): string | null {
  const v = value.trim();
  if (!v) return null;
  if (!isValidPhone(v)) return "Must have 7–15 digits (e.g. +1 555 123 4567).";
  if ((country === "CA" || country === "US") && !v.startsWith("+")) {
    const d = v.replace(/\D/g, "");
    if (!(d.length === 10 || (d.length === 11 && d.startsWith("1")))) {
      return "Enter a 10-digit number, or start with + and the country code.";
    }
  }
  return null;
}

function usePhoneAvailability(value: string, enabled: boolean): FieldAvailabilityState {
  const [state, setState] = useState<FieldAvailabilityState>({ status: "idle" });
  useEffect(() => {
    if (!enabled) {
      setState({ status: "idle" });
      return;
    }
    if (!isValidPhone(value)) {
      setState({ status: "idle" });
      return;
    }
    setState({ status: "checking" });
    const t = setTimeout(async () => {
      try {
        const res = await checkSignupPhoneAvailability(value.trim());
        setState(res.available ? { status: "ok" } : { status: "bad", message: "This phone number is already being used." });
      } catch {
        setState({ status: "bad", message: "Could not verify phone. Try again." });
      }
    }, 450);
    return () => clearTimeout(t);
  }, [value, enabled]);
  return state;
}

function makeSuggestions(slug: string) {
  const base = slugify(slug);
  if (!base) return [];
  const tail = ["logistics", "transport", "trucking", "carrier", "inc", "llc"];
  return tail.map((t) => `${base}-${t}`).slice(0, 5);
}

type Step = "signup" | "otp";

function baseDomainFromHost(hostname: string) {
  const parts = hostname.split(".");
  if (parts.length <= 2) return hostname;
  return parts.slice(-2).join(".");
}

function sanitizeProvisionError(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const lower = raw.toLowerCase();
  if (lower.includes("company_profile") && lower.includes("does not exist")) {
    return "Setup failed because a required table is missing. Please retry.";
  }
  if (lower.includes("alembic failed") || lower.includes("migration")) {
    return "Setup failed during database provisioning. Please retry.";
  }
  return "Setup failed. Please retry.";
}

export type SignupPageProps = {
  /**
   * True when this page is rendered at /create-workspace for anonymous visitors (landing CTA).
   * Tenant-subdomain visitors are redirected to apex /create-workspace instead of /signup.
   */
  publicWorkspaceEntry?: boolean;
};

export default function SignupPage({ publicWorkspaceEntry = false }: SignupPageProps = {}) {
  const nav = useNavigate();
  const { authReady, isAuthenticated, session } = useAuth();
  const [intakeGateReady, setIntakeGateReady] = useState(!publicWorkspaceEntry);
  const [intakeGateBlocked, setIntakeGateBlocked] = useState(false);
  const [intakeEmailLocked, setIntakeEmailLocked] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [selectedPackageCode, setSelectedPackageCode] = useState<string | null>(null);

  // Step 1 (basic)
  const [workspaceSlug, setWorkspaceSlug] = useState("");
  const [email, setEmail] = useState("");
  const [confirmEmail, setConfirmEmail] = useState("");

  // Step 2 (details required by backend)
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [mobilePhone, setMobilePhone] = useState("");
  const [workPhone, setWorkPhone] = useState("");
  const [ownerAddr, setOwnerAddr] = useState({ street: "", city: "", region: "", postal: "", country: "" });
  const [countryTouched, setCountryTouched] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [acceptTerms, setAcceptTerms] = useState(false);
  const [isOwnerOrAdmin, setIsOwnerOrAdmin] = useState(true);
  const [plan, setPlan] = useState("trial");

  // OTP
  const [otp, setOtp] = useState("");
  const [attemptId, setAttemptId] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string | null>(null);
  const [newSlug, setNewSlug] = useState("");
  const [resumeBusy, setResumeBusy] = useState(false);
  const [changeSlugBusy, setChangeSlugBusy] = useState(false);
  const [retryBusy, setRetryBusy] = useState(false);
  const [showResume, setShowResume] = useState(false);
  const [resumePrompt, setResumePrompt] = useState<string | null>(null);
  const [resumeCtaLabel, setResumeCtaLabel] = useState("Continue previous signup");
  const [resumeCandidate, setResumeCandidate] = useState<any | null>(null);

  const [slugState, setSlugState] = useState<SlugState>({ status: "idle" });
  const [emailAvailState, setEmailAvailState] = useState<FieldAvailabilityState>({ status: "idle" });
  const [busy, setBusy] = useState(false);
  const [resendBusy, setResendBusy] = useState(false);
  const [step, setStep] = useState<Step>("signup");

  const [serverMsg, setServerMsg] = useState<string | null>(null);
  const [needsRestart, setNeedsRestart] = useState(false);
  const messageRef = useRef<HTMLDivElement | null>(null);
  // The message box sits below a long form: bring every message (especially errors) into view.
  useEffect(() => {
    if (serverMsg) messageRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [serverMsg]);
  const [workspaceUrl, setWorkspaceUrl] = useState<string | null>(null);
  const [polling, setPolling] = useState(false);
  const [reservationExpiresAt, setReservationExpiresAt] = useState<string | null>(null);
  const [provisionError, setProvisionError] = useState<string | null>(null);
  const [attemptState, setAttemptState] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [breachCheckStatus, setBreachCheckStatus] = useState<"idle" | "checking" | "breached" | "ok">("idle");

  const normalizedSlug = useMemo(() => slugify(workspaceSlug), [workspaceSlug]);
  /** Both fields filled but differ — confirm exists to catch typos; surface it live, not only on submit. */
  const emailConfirmMismatch = useMemo(() => {
    const e = email.trim();
    const c = confirmEmail.trim();
    if (!e || !c) return false;
    return e.toLowerCase() !== c.toLowerCase();
  }, [email, confirmEmail]);
  const isOtpEntryAllowed = !attemptState || attemptState === "OTP_SENT";
  const passwordValidation = useMemo(() => getPasswordValidation(password), [password]);
  const passwordsMatch = passwordValidation.trimmed === confirmPassword.trim();
  const slugAvailabilityBlocksSignup =
    slugState.status === "checking" || slugState.status === "bad";
  const emailAvailabilityBlocksSignup =
    !isAuthenticated &&
    (emailConfirmMismatch ||
      emailAvailState.status === "checking" ||
      emailAvailState.status === "bad" ||
      emailAvailState.status === "taken");
  const mobileAvailState = usePhoneAvailability(mobilePhone, step === "signup" && !isAuthenticated);
  const workAvailState = usePhoneAvailability(workPhone, step === "signup" && !isAuthenticated);
  const phoneAvailabilityBlocksSignup =
    !isAuthenticated &&
    [mobileAvailState, workAvailState].some((st) => st.status === "checking" || st.status === "bad");

  // Password is chosen at the OTP step (the only commit point), not on the signup form.
  const verifyDisabled =
    busy ||
    !passwordValidation.valid ||
    !passwordsMatch ||
    breachCheckStatus === "checking" ||
    breachCheckStatus === "breached";

  const sendOtpDisabled =
    busy ||
    slugAvailabilityBlocksSignup ||
    emailAvailabilityBlocksSignup ||
    phoneAvailabilityBlocksSignup;

  // Have I Been Pwned check when sync validation passes (debounced)
  const currentPasswordTrimmedRef = useRef<string>("");
  useEffect(() => {
    currentPasswordTrimmedRef.current = passwordValidation.trimmed;
    if (!passwordValidation.valid || passwordValidation.trimmed.length < PASSWORD_MIN_LENGTH) {
      setBreachCheckStatus("idle");
      return;
    }
    const trimmed = passwordValidation.trimmed;
    const t = setTimeout(async () => {
      setBreachCheckStatus("checking");
      try {
        const breached = await checkHaveIBeenPwned(trimmed);
        if (currentPasswordTrimmedRef.current === trimmed) {
          setBreachCheckStatus(breached ? "breached" : "ok");
        }
      } catch {
        if (currentPasswordTrimmedRef.current === trimmed) {
          setBreachCheckStatus("idle");
        }
      }
    }, 500);
    return () => clearTimeout(t);
  }, [passwordValidation.valid, passwordValidation.trimmed]);

  const inputClass = (hasError: boolean) =>
    `w-full rounded-lg bg-slate-950 border px-3 py-1.5 text-sm outline-none focus:border-indigo-500 ${
      hasError ? "border-rose-500" : "border-slate-800"
    }`;

  useEffect(() => {
    const tenantSlug = getTenantSlugFromHost();
    if (!tenantSlug) return;
    const path = publicWorkspaceEntry ? "create-workspace" : "signup";
    const target = new URL(`https://truckerp.me/${path}`);
    const current = new URL(window.location.href);
    current.searchParams.forEach((value, key) => {
      target.searchParams.set(key, value);
    });
    target.searchParams.set("from", current.hostname);
    if (target.toString() !== current.toString()) {
      window.location.replace(target.toString());
    }
  }, [publicWorkspaceEntry]);

  useEffect(() => {
    if (!publicWorkspaceEntry) {
      setIntakeGateReady(true);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const params = new URLSearchParams(window.location.search);
        const token = params.get("intake_token");
        if (token) {
          try {
            const data = await consumeWorkspaceIntakeToken(token);
            if (cancelled) return;
            setFirstName(data.first_name);
            setLastName(data.last_name);
            setEmail(data.email);
            setConfirmEmail(data.email);
            setIntakeEmailLocked(true);
            setMobilePhone(data.phone_number);
            setCompanyName(data.company_name);
            setSelectedPackageCode(data.selected_package_code);
            nav("/create-workspace", { replace: true });
            setIntakeGateReady(true);
            setIntakeGateBlocked(false);
            return;
          } catch {
            if (cancelled) return;
            const sess = await getWorkspaceIntakeSession();
            if (sess) {
              setFirstName(sess.first_name);
              setLastName(sess.last_name);
              setEmail(sess.email);
              setConfirmEmail(sess.email);
              setIntakeEmailLocked(true);
              setMobilePhone(sess.phone_number);
          setCompanyName(sess.company_name);
              setSelectedPackageCode(sess.selected_package_code);
              nav("/create-workspace", { replace: true });
              setIntakeGateReady(true);
              setIntakeGateBlocked(false);
              return;
            }
            setIntakeGateBlocked(true);
            setIntakeGateReady(true);
            return;
          }
        }
        const sess = await getWorkspaceIntakeSession();
        if (cancelled) return;
        if (sess) {
          setFirstName(sess.first_name);
          setLastName(sess.last_name);
          setEmail(sess.email);
          setConfirmEmail(sess.email);
          setIntakeEmailLocked(true);
          setMobilePhone(sess.phone_number);
          setCompanyName(sess.company_name);
          setSelectedPackageCode(sess.selected_package_code);
          setIntakeGateBlocked(false);
        } else {
          setIntakeGateBlocked(true);
        }
        setIntakeGateReady(true);
      } catch {
        if (!cancelled) {
          setIntakeGateBlocked(true);
          setIntakeGateReady(true);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [publicWorkspaceEntry, nav]);

  // The OTP screen is shown only while the server confirms a valid wi_draft cookie (nothing is kept in localStorage).
  useEffect(() => {
    try {
      localStorage.removeItem("signupDraft"); // old versions stored the form (and the OTP step) here
    } catch {
      /* storage unavailable */
    }
    let cancelled = false;
    getSignupDraft()
      .then((d) => {
        if (cancelled || !d?.active) return;
        if (d.email) {
          setEmail(d.email);
          setConfirmEmail(d.email);
        }
        if (d.workspace_slug) setWorkspaceSlug(d.workspace_slug);
        setStep("otp");
      })
      .catch(() => {
        /* no draft or offline: stay on the signup form */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return;
    if (session?.requires_account_setup) {
      nav("/company-setup");
      return;
    }
    nav("/dashboard");
  }, [isAuthenticated, session, nav]);

  useEffect(() => {
    if (!attemptId) return;
    getSignupStatus(attemptId)
      .then((status) => {
        if (status?.state) {
          setAttemptState(status.state);
        }
        if (status?.state === "OTP_SENT") {
          setStep("otp");
        }
        if (status?.state === "OTP_VERIFIED" || status?.state === "PROVISIONED") {
          setStep("otp");
        }
        if (status?.state === "OTP_VERIFIED" || status?.state === "PROVISIONING") {
          if (status?.db_status === "READY" && normalizedSlug) {
            const baseDomain = baseDomainFromHost(window.location.hostname);
            window.location.href = `https://${normalizedSlug}.${baseDomain}/company-setup`;
          } else {
            setPolling(true);
          }
        }
        if (status?.reservation_expires_at) {
          setReservationExpiresAt(status.reservation_expires_at);
        }
        if (status?.db_status === "ERROR") {
          setPolling(false);
          setProvisionError(sanitizeProvisionError(status?.provision_error));
          setServerMsg("We couldn’t finish setting up your workspace. Please try again.");
        }
      })
      .catch(() => {
        // ignore status failures
      });
  }, [attemptId, normalizedSlug]);

  useEffect(() => {
    if (!polling || !attemptId) return;
    let cancelled = false;

    const tick = async () => {
      try {
        const status = await getSignupStatus(attemptId);
        if (status?.db_status === "ERROR") {
          setPolling(false);
          setProvisionError(sanitizeProvisionError(status?.provision_error));
          setServerMsg("We couldn’t finish setting up your workspace. Please try again.");
          return;
        }
        if (status?.db_status === "READY") {
          const baseDomain = baseDomainFromHost(window.location.hostname);
          const url = `https://${normalizedSlug}.${baseDomain}/company-setup`;
          window.location.href = url;
          return;
        }
      } catch {
        // ignore polling errors
      }
      if (!cancelled) {
        setTimeout(tick, 5000);
      }
    };

    tick();
    return () => {
      cancelled = true;
    };
  }, [attemptId, normalizedSlug, polling]);

  useEffect(() => {
    if (step !== "signup") return;
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !normalizedSlug) {
      setShowResume(false);
      setResumePrompt(null);
      setResumeCandidate(null);
      return;
    }
    const t = setTimeout(async () => {
      try {
        const res: any = await resumeSignup({ email: trimmedEmail, slug: normalizedSlug });
        const state = res?.state;
        const cta =
          state === "PROVISIONED"
            ? "Go to workspace"
            : state === "PROVISIONING"
            ? "Finish setup"
            : state === "OTP_VERIFIED"
            ? "Continue setup"
            : "Continue previous signup";
        setResumeCandidate(res);
        setResumePrompt("Resume signup found — continue where you left off.");
        setResumeCtaLabel(cta);
        setShowResume(true);
      } catch {
        setShowResume(false);
        setResumePrompt(null);
        setResumeCandidate(null);
      }
    }, 500);
    return () => clearTimeout(t);
  }, [email, normalizedSlug, step]);

  // Debounced slug availability check (only when slug is long enough to be valid)
  useEffect(() => {
    setServerMsg(null);
    setWorkspaceUrl(null);

    if (!normalizedSlug) {
      setSlugState({ status: "idle" });
      return;
    }
    // Backend requires min 3 chars; avoid "checking" for partial input
    if (normalizedSlug.length < 3) {
      setSlugState({ status: "idle" });
      return;
    }

    setSlugState({ status: "checking" });
    const t = setTimeout(async () => {
      try {
        const res: any = await checkSlugAvailability(normalizedSlug);
        if (res?.available) {
          setSlugState({ status: "ok", suggestions: res?.suggestions });
        } else {
          setSlugState({
            status: "bad",
            message: "Slug is not available",
            suggestions: res?.suggestions?.length ? res.suggestions : makeSuggestions(normalizedSlug),
          });
        }
      } catch (e: any) {
        setSlugState({
          status: "bad",
          message: e?.message?.slice(0, 200) || "Invalid slug",
          suggestions: makeSuggestions(normalizedSlug),
        });
      }
    }, 450);

    return () => clearTimeout(t);
  }, [normalizedSlug]);

  // Debounced email check vs platform signup (UX only). Per-tenant auth allows the same email in different tenant DBs; login is always workspace-scoped.
  useEffect(() => {
    if (step !== "signup") {
      setEmailAvailState({ status: "idle" });
      return;
    }
    if (isAuthenticated || (publicWorkspaceEntry && intakeEmailLocked)) {
      // Signed-in, or the address came from the validated emailed-link session: it was already checked on the first page and the backend
      // re-checks it (matching the link and uniqueness) when signup starts. No second availability request (owner 2026-12-14).
      setEmailAvailState({ status: "ok" });
      return;
    }
    const trimmed = email.trim();
    if (!trimmed || !isValidEmailFormat(trimmed)) {
      setEmailAvailState({ status: "idle" });
      return;
    }

    setEmailAvailState({ status: "checking" });
    const t = setTimeout(async () => {
      try {
        const res = await checkSignupEmailAvailability(trimmed);
        if (res.available) {
          setEmailAvailState({ status: "ok" });
        } else {
          setEmailAvailState({
            status: "taken",
            message:
              "This email already has a TruckERP account. Sign in, then use Create workspace to add another company.",
          });
        }
      } catch {
        setEmailAvailState({
          status: "bad",
          message: "Could not verify email. Try again.",
        });
      }
    }, 450);
    return () => clearTimeout(t);
  }, [email, step, isAuthenticated, publicWorkspaceEntry, intakeEmailLocked]);

  const ownerPostal = postalRule(ownerAddr.country);

  function setAddrField(field: "street" | "city" | "region" | "postal" | "country", value: string) {
    setOwnerAddr((a) => ({ ...a, [field]: value }));
    clearFieldError("addr" + field.charAt(0).toUpperCase() + field.slice(1));
  }

  useEffect(() => {
    let cancelled = false;
    detectCountryByIp().then((code) => {
      if (cancelled || !code) return;
      setOwnerAddr((a) => (a.country || countryTouched ? a : { ...a, country: code }));
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function resetMessages() {
    setServerMsg(null);
    setNeedsRestart(false);
    setWorkspaceUrl(null);
    setFieldErrors({});
  }

  function clearFieldError(field: string) {
    setFieldErrors((prev) => {
      if (!prev[field]) return prev;
      const next = { ...prev };
      delete next[field];
      return next;
    });
  }

  function validateBasic(): string | null {
    const errors: Record<string, string> = {};
    if (!normalizedSlug) errors.workspaceSlug = "Please choose a workspace slug.";
    if (!email.trim()) errors.email = "Please enter your email.";
    else if (!isValidEmailFormat(email)) errors.email = "Enter a valid email (e.g. you@company.com).";
    if (!confirmEmail.trim()) errors.confirmEmail = "Please confirm your email.";
    if (email.trim() && confirmEmail.trim() && email.trim().toLowerCase() !== confirmEmail.trim().toLowerCase()) {
      errors.email = "Emails do not match.";
      errors.confirmEmail = "Emails do not match.";
    }
    setFieldErrors(errors);
    return errors.workspaceSlug || errors.email || errors.confirmEmail || null;
  }

  function validateDetails(): string | null {
    const errors: Record<string, string> = {};
    if (!firstName.trim()) errors.firstName = "First name is required.";
    if (!lastName.trim()) errors.lastName = "Last name is required.";
    if (!mobilePhone.trim() && !workPhone.trim()) errors.mobilePhone = "Enter a mobile phone or a work phone.";
    const mobileErr = phoneProblem(mobilePhone, ownerAddr.country);
    const workErr = phoneProblem(workPhone, ownerAddr.country);
    if (mobileErr) errors.mobilePhone = `Mobile phone: ${mobileErr}`;
    if (workErr) errors.workPhone = `Work phone: ${workErr}`;
    if (!ownerAddr.street.trim()) errors.addrStreet = "Street address is required.";
    else if (!ownerAddr.city.trim()) errors.addrCity = "City is required.";
    else if (!ownerAddr.region.trim()) errors.addrRegion = `${ownerPostal.regionLabel} is required.`;
    else if (!ownerAddr.country) errors.addrCountry = "Country is required.";
    else if (!ownerAddr.postal.trim()) errors.addrPostal = `${ownerPostal.label} is required.`;
    else if (!ownerPostal.valid(ownerAddr.postal)) errors.addrPostal = ownerPostal.error;
    if (!acceptTerms) errors.acceptTerms = "You must accept the terms.";
    if (!isOwnerOrAdmin) errors.isOwnerOrAdmin = "You must confirm you are authorized.";
    setFieldErrors(errors);
    return (
      errors.firstName ||
      errors.lastName ||
      errors.mobilePhone ||
      errors.workPhone ||
      errors.addrStreet ||
      errors.addrCity ||
      errors.addrRegion ||
      errors.addrCountry ||
      errors.addrPostal ||
      errors.acceptTerms ||
      errors.isOwnerOrAdmin ||
      null
    );
  }

  async function onSignup(e: React.FormEvent) {
    e.preventDefault();
    resetMessages();

    if (authReady && isAuthenticated) {
      nav("/add-workspace");
      return;
    }

    const err1 = validateBasic();
    if (err1) {
      setServerMsg(err1);
      return;
    }
    const err2 = validateDetails();
    if (err2) {
      setServerMsg(err2);
      return;
    }
    if (slugState.status === "checking") {
      setServerMsg("Checking slug availability…");
      return;
    }
    if (slugState.status === "bad") {
      setServerMsg("Choose an available workspace slug.");
      return;
    }
    if (emailAvailState.status === "checking") {
      setServerMsg("Checking email…");
      return;
    }
    if (emailAvailState.status === "bad") {
      setServerMsg(emailAvailState.message);
      return;
    }
    if (emailAvailState.status === "taken") {
      setServerMsg(emailAvailState.message);
      return;
    }
    for (const st of [mobileAvailState, workAvailState]) {
      if (st.status === "checking") {
        setServerMsg("Checking phone…");
        return;
      }
      if (st.status === "bad") {
        setServerMsg(st.message);
        return;
      }
    }

    setBusy(true);
    try {
      const currentKey = idempotencyKey || (crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`);
      setIdempotencyKey(currentKey);
      const res: any = await signup(
        {
          attempt_id: attemptId || undefined,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          email: email.trim(),
          confirm_email: confirmEmail.trim(),
          mobile_phone: mobilePhone.trim(),
          work_phone: workPhone.trim(),
          address: {
            street: ownerAddr.street.trim(),
            city: ownerAddr.city.trim(),
            region: ownerAddr.region.trim(),
            postal: ownerAddr.postal.trim(),
            country: ownerAddr.country,
          },
          slug: normalizedSlug,
          plan,
          accept_terms: acceptTerms,
          is_owner_or_admin: isOwnerOrAdmin,
        } as any,
        currentKey
      );
      if ((res as any)?.code === "ACCOUNT_EXISTS" || (res as any)?.next_step === "SIGN_IN") {
        setServerMsg(
          "You already have an account with this email. Sign in, then use “Create workspace” on the login page to start a new company.",
        );
        return;
      }
      // Single-step signup: backend creates workspace and returns redirect_url; go there
      if ((res as any)?.redirect_url) {
        window.location.href = (res as any).redirect_url;
        return;
      }
      if ((res as any)?.requires_otp) {
        // Nothing is stored yet except the OTP; the signed wi_draft cookie holds the form (15 min).
        setAttemptState("OTP_SENT");
        setStep("otp");
        setServerMsg("OTP sent. Please check your email.");
        return;
      }
      // Legacy OTP flow (if backend ever returns attempt_id without redirect_url)
      if (res?.attempt_id ?? res?.tenant_id != null) setAttemptId(String(res?.attempt_id ?? res?.tenant_id));
      setAttemptState("OTP_SENT");
      setStep("otp");
      setServerMsg(res?.message || "OTP sent. Please check your email.");
    } catch (e: any) {
      const msg: string = e?.message?.slice(0, 400) || "Signup failed";
      setServerMsg(msg);
      // 403: the emailed-link cookie is missing or expired; 400 session expired: start again from the intake form.
      const st = (e as { status?: number })?.status;
      setNeedsRestart(st === 403 || (st === 400 && /session expired/i.test(msg)));
    } finally {
      setBusy(false);
    }
  }

  async function onVerifyOtp(e: React.FormEvent) {
    e.preventDefault();
    resetMessages();

    if (!isOtpEntryAllowed) {
      setServerMsg("This signup is already verified. Continue setup.");
      return;
    }

    if (!otp.trim()) {
      setFieldErrors({ otp: "Enter the OTP code." });
      setServerMsg("Enter the OTP code.");
      return;
    }
    if (!passwordValidation.valid) {
      setFieldErrors({ password: passwordValidation.message || "Choose a stronger password." });
      setServerMsg(passwordValidation.message || "Choose a stronger password.");
      return;
    }
    if (!passwordsMatch) {
      setFieldErrors({ confirmPassword: "Passwords do not match." });
      setServerMsg("Passwords do not match.");
      return;
    }
    if (breachCheckStatus === "breached") {
      setServerMsg("This password has been exposed in a data breach. Choose a different one.");
      return;
    }

    setBusy(true);
    try {
      const res: any = await verifyOtp({
        email: email.trim(),
        otp: otp.trim(),
        password: passwordValidation.trimmed,
        confirm_password: confirmPassword.trim(),
      });

      if (res?.success) {
        setServerMsg(res?.message || "Verified.");
        if (res?.tenant_status === "READY") {
          setAttemptState("PROVISIONED");
        } else if (res?.poll_url) {
          setAttemptState("PROVISIONING");
        } else {
          setAttemptState("OTP_VERIFIED");
        }

        // Store for setup flow (prevents default tenant=1 issues)
        if (res?.tenant_id != null) localStorage.setItem("setup_tenant_id", String(res.tenant_id));
        if (res?.slug) localStorage.setItem("setup_slug", String(res.slug));

        const redirectUrl = res?.company_setup_url ?? res?.workspace_url;
        if (redirectUrl) {
          setWorkspaceUrl(redirectUrl);
          setPolling(false);
          window.location.href = redirectUrl;
          return;
        }
        if (res?.poll_url) {
          setServerMsg("Setting up your workspace. Please wait...");
          setPolling(true);
        }
      } else {
        setServerMsg(res?.message || "OTP verification failed");
      }
    } catch (e: any) {
      let msg: string = e?.message?.slice(0, 400) || "OTP verification failed";
      try {
        const j = JSON.parse(e?.message ?? "");
        if (j?.detail && typeof j.detail === "string") msg = j.detail;
      } catch {
        /* keep raw */
      }
      // 409: the web address was taken since the form was sent. Nothing was created; go back and pick another.
      // 400 "session expired": the signed draft cookie is gone; start again from the form.
      if (
        (e as { status?: number })?.status === 409 ||
        ((e as { status?: number })?.status === 400 && /signup session expired/i.test(msg))
      ) {
        setOtp("");
        setStep("signup");
      }
      setServerMsg(msg);
    } finally {
      setBusy(false);
    }
  }

  async function onResendOtp() {
    resetMessages();
    if (!email.trim()) {
      setServerMsg("Enter your email above first.");
      return;
    }
    setResendBusy(true);
    try {
      const res: any = await resendOtp({ email: email.trim() });
      if (res?.status === "already_verified") {
        setServerMsg("Already verified. Continue to login or setup.");
        if (res?.setup_url) {
          window.location.href = res.setup_url;
        }
        return;
      }
      if (res?.reservation_expires_at) {
        setReservationExpiresAt(res.reservation_expires_at);
      }
      setServerMsg(res?.message || "OTP resent. Please check your email.");
    } catch (e: any) {
      let msg: string = e?.message?.slice(0, 300) || "Resend failed";
      try {
        const j = JSON.parse(e?.message ?? "");
        if (j?.detail && typeof j.detail === "string") msg = j.detail;
      } catch {
        /* keep raw */
      }
      if ((e as { status?: number })?.status === 400 && /signup session expired/i.test(msg)) {
        setOtp("");
        setStep("signup");
      }
      setServerMsg(msg);
    } finally {
      setResendBusy(false);
    }
  }

  async function onResumeSignup() {
    resetMessages();
    if (!email.trim() || !normalizedSlug) {
      setServerMsg("Enter your email and slug to resume.");
      return;
    }
    setResumeBusy(true);
    try {
      const res: any = await resumeSignup({ email: email.trim(), slug: normalizedSlug });
      if (res?.attempt_id) setAttemptId(res.attempt_id);
      if (res?.slug) setWorkspaceSlug(res.slug);
      if (res?.first_name) setFirstName(res.first_name);
      if (res?.last_name) setLastName(res.last_name);
      if (res?.company_name) setCompanyName(res.company_name);
      if (res?.phone) setMobilePhone(res.phone);
      if (res?.plan) setPlan(res.plan);
      if (res?.reservation_expires_at) setReservationExpiresAt(res.reservation_expires_at);
      if (res?.state) {
        setStep("otp");
        setAttemptState(res.state);
      }
      const baseDomain = baseDomainFromHost(window.location.hostname);
      if (res?.state === "PROVISIONED" && res?.slug) {
        setWorkspaceUrl(`https://${res.slug}.${baseDomain}`);
        setServerMsg("Workspace is ready. Go to workspace.");
        return;
      }
      if (res?.state === "PROVISIONING" && res?.slug) {
        setServerMsg("Workspace provisioning in progress. Finish setup when ready.");
        setPolling(true);
        return;
      }
      if (res?.state === "OTP_VERIFIED" && res?.slug) {
        setWorkspaceUrl(`https://${res.slug}.${baseDomain}/company-setup`);
        setServerMsg("Email verified. Continue setup.");
        return;
      }
      setServerMsg("Signup resumed. Enter your OTP.");
    } catch (e: any) {
      setServerMsg(e?.message?.slice(0, 300) || "Resume failed");
    } finally {
      setResumeBusy(false);
    }
  }

  function onContinueAfterVerify() {
    resetMessages();
    const baseDomain = baseDomainFromHost(window.location.hostname);
    if (attemptState === "PROVISIONED" && normalizedSlug) {
      window.location.href = `https://${normalizedSlug}.${baseDomain}/company-setup`;
      return;
    }
    setServerMsg("Setting up your workspace. Please wait...");
    setPolling(true);
  }

  async function onChangeSlug() {
    resetMessages();
    if (!attemptId) {
      setServerMsg("Missing signup attempt.");
      return;
    }
    if (!newSlug.trim()) {
      setFieldErrors({ newSlug: "Enter a new slug." });
      setServerMsg("Enter a new slug.");
      return;
    }
    setChangeSlugBusy(true);
    try {
      const res: any = await changeSignupSlug({ attempt_id: attemptId, new_slug: newSlug.trim() });
      if (res?.slug) {
        setWorkspaceSlug(res.slug);
        if (res?.reservation_expires_at) setReservationExpiresAt(res.reservation_expires_at);
        setNewSlug("");
        setServerMsg("Slug updated. Continue with OTP.");
      }
    } catch (e: any) {
      setServerMsg(e?.message?.slice(0, 300) || "Change slug failed");
    } finally {
      setChangeSlugBusy(false);
    }
  }

  async function onRetryProvisioning() {
    resetMessages();
    if (!attemptId) {
      setServerMsg("Missing signup attempt.");
      return;
    }
    setRetryBusy(true);
    setProvisionError(null);
    try {
      const res: any = await retryProvisioning({ attempt_id: attemptId });
      if (res?.company_setup_url) {
        window.location.href = res.company_setup_url;
        return;
      }
      setServerMsg("Provisioning restarted. Please wait...");
      setPolling(true);
    } catch (e: any) {
      setServerMsg(e?.message?.slice(0, 300) || "Retry provisioning failed");
    } finally {
      setRetryBusy(false);
    }
  }

  async function onCancelSignup() {
    setConfirmCancel(false);
    resetMessages();
    try {
      await cancelSignup();
      setAttemptId(null);
      setReservationExpiresAt(null);
      setAttemptState(null);
      setOtp("");
      setStep("signup");
      // /cancel-signup cleared wi_draft and wi_continue, so this page cannot continue: go home with a notice.
      nav("/", { replace: true, state: { notice: "Signup cancelled. You can start again any time." } });
    } catch (e: any) {
      setServerMsg(e?.message?.slice(0, 300) || "Cancel failed");
    }
  }

  if (publicWorkspaceEntry && authReady && isAuthenticated) {
    return <Navigate to="/add-workspace" replace />;
  }

  if (publicWorkspaceEntry && !intakeGateReady) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-6 py-12">
        <div className="flex items-center gap-3 text-slate-300 text-sm">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-slate-600 border-t-indigo-400" />
          Verifying your invite…
        </div>
      </div>
    );
  }

  if (publicWorkspaceEntry && intakeGateBlocked) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center space-y-4">
          <h1 className="text-xl font-bold">Link required</h1>
          <p className="text-sm text-slate-400 leading-relaxed">
            Open your workspace signup from the email we sent, or request a new link to continue.
          </p>
          <Link
            to="/workspace-intake"
            className="inline-flex items-center justify-center rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:opacity-95"
          >
            Request a new link
          </Link>
          <div>
            <Link to="/" className="text-sm text-slate-500 hover:text-slate-300">
              Back to home
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-4 py-4 sm:px-6">
      <div
        className={`w-full rounded-2xl border border-slate-800 bg-slate-900/40 ${
          step === "signup" ? "max-w-[800px] p-5 sm:p-6" : "max-w-lg p-8"
        }`}
      >
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="text-sm font-semibold text-slate-400">TruckERP</div>
            <h1 className="text-2xl font-bold tracking-tight">Create your workspace</h1>
            {selectedPackageCode ? (
              <p className="mt-1 text-xs text-slate-500">Package: {selectedPackageCode}</p>
            ) : null}
          </div>
          <button className="text-sm text-slate-400 hover:text-slate-200" onClick={() => nav("/")} type="button">
            Back to home
          </button>
        </div>

        <p className="mt-1 text-sm text-slate-400">Choose a workspace slug (your subdomain) and verify your email.</p>

        {authReady && isAuthenticated && step === "signup" ? (
          <div className="mt-4 rounded-xl border border-sky-800/60 bg-sky-950/30 p-3 text-sm text-sky-200">
            You’re already signed in. To add another company, open{" "}
            <Link to="/add-workspace" className="font-medium text-sky-100 underline">
              Add workspace
            </Link>
            . This form is for brand-new accounts only.
          </div>
        ) : null}

        {serverMsg ? (
          <div
            ref={messageRef}
            role="alert"
            className="mt-4 rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-200"
          >
            {polling ? (
              <div className="space-y-2">
                <div className="flex items-center gap-3">
                  <div className="h-4 w-4 animate-spin rounded-full border-2 border-slate-600 border-t-indigo-400" />
                  <div>{serverMsg}</div>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div className="h-full w-1/2 animate-pulse rounded-full bg-indigo-500/70" />
                </div>
                <div className="text-xs text-slate-400">Provisioning database and workspace…</div>
              </div>
            ) : (
              <>
                <div>{serverMsg}</div>
                {needsRestart ? (
                  <div className="mt-2">
                    <button
                      type="button"
                      className="text-indigo-400 hover:underline font-medium"
                      onClick={() => nav("/workspace-intake")}
                    >
                      Start again
                    </button>
                  </div>
                ) : null}
                {serverMsg && serverMsg.toLowerCase().includes("already exists") ? (
                  <div className="mt-2">
                    <button
                      type="button"
                      className="text-indigo-400 hover:underline font-medium"
                      onClick={() => nav("/login")}
                    >
                      Sign in to your workspace
                    </button>
                  </div>
                ) : null}
              </>
            )}
            {provisionError && !polling ? (
              <div className="mt-2 text-xs text-rose-300">{provisionError}</div>
            ) : null}
            {workspaceUrl ? (
              <div className="mt-2">
                <a className="text-indigo-400 hover:underline" href={workspaceUrl}>
                  Open workspace
                </a>
              </div>
            ) : null}
          </div>
        ) : null}

        {step === "signup" && showResume ? (
          <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300">
            <div className="text-slate-400">{resumePrompt || "Continue previous signup."}</div>
            <button
              type="button"
              className="mt-2 text-sm text-indigo-400 hover:underline disabled:opacity-60"
              onClick={onResumeSignup}
              disabled={resumeBusy}
            >
              {resumeBusy ? "Checking…" : resumeCtaLabel}
            </button>
          </div>
        ) : null}

        {step === "signup" ? (
          <form onSubmit={onSignup} className="mt-4 space-y-3">
            <div className="grid grid-cols-1 gap-x-6 gap-y-3 md:grid-cols-2">
              <section aria-labelledby="account-heading" className="space-y-3">
                <h2 id="account-heading" className="text-sm font-semibold text-slate-200">Account</h2>
            <div>
              <label className="block text-sm text-slate-400 mb-1">Workspace slug</label>
              <input
                value={workspaceSlug}
                onChange={(e) => {
                  setWorkspaceSlug(e.target.value);
                  clearFieldError("workspaceSlug");
                }}
                className={inputClass(Boolean(fieldErrors.workspaceSlug))}
                placeholder="e.g. amir-logistics"
                autoComplete="off"
              />
              <div className="mt-2 text-xs text-slate-500">
                Your URL will be:{" "}
                <span className="text-slate-300">{normalizedSlug || "your-slug"}.truckerp.me</span>
              </div>

              <div className="mt-2 text-xs">
                {slugState.status === "idle" ? null : slugState.status === "checking" ? (
                  <span className="text-slate-400">Checking availability…</span>
                ) : slugState.status === "ok" ? (
                  <span className="text-emerald-400">Available</span>
                ) : (
                  <span className="text-amber-300">{slugState.message}</span>
                )}
              </div>

              {slugState.status === "bad" && slugState.suggestions?.length ? (
                <div className="mt-3">
                  <div className="text-xs text-slate-500 mb-2">Try one of these:</div>
                  <div className="flex flex-wrap gap-2">
                    {slugState.suggestions.map((s) => (
                      <button
                        key={s}
                        type="button"
                        className="rounded-full border border-slate-800 bg-slate-950/40 px-3 py-1 text-xs text-slate-200 hover:bg-slate-900"
                        onClick={() => setWorkspaceSlug(s)}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                  <div className="mt-2 text-xs text-slate-400">
                    If you already started signup with this slug and email, we can resend the OTP.
                  </div>
                </div>
              ) : null}
            </div>

            {publicWorkspaceEntry && intakeEmailLocked ? (
              <div data-testid="verified-email">
                <p className="block text-sm text-slate-400 mb-1">Email</p>
                <p className="text-sm text-slate-100 break-all">{email}</p>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-emerald-400" role="status">
                  <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true"><path d="M4 10.5l4 4 8-9" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  Email link verified
                </p>
              </div>
            ) : (
              <>
            <div>
              <label className="block text-sm text-slate-400 mb-1">Email</label>
              <input
                type="email"
                value={email}
                readOnly={publicWorkspaceEntry && intakeEmailLocked}
                onChange={(e) => {
                  if (publicWorkspaceEntry && intakeEmailLocked) return;
                  setEmail(e.target.value);
                  clearFieldError("email");
                  clearFieldError("confirmEmail");
                }}
                className={inputClass(
                  Boolean(fieldErrors.email) ||
                    emailConfirmMismatch ||
                    emailAvailState.status === "bad" ||
                    emailAvailState.status === "taken",
                )}
                placeholder="you@company.com"
                autoComplete="email"
              />
              {fieldErrors.email ? (
                <p className="mt-1 text-xs text-rose-200" role="alert">
                  {fieldErrors.email}
                </p>
              ) : emailConfirmMismatch ? (
                <p className="mt-1 text-xs text-rose-200" role="alert">
                  Emails do not match — use the same address as in &quot;Confirm email&quot; below.
                </p>
              ) : null}
              {!fieldErrors.email && !emailConfirmMismatch && emailAvailState.status === "checking" ? (
                <p className="mt-1 text-xs text-slate-400" role="status">
                  Checking email…
                </p>
              ) : null}
              {!fieldErrors.email && !emailConfirmMismatch && emailAvailState.status === "ok" ? (
                <p className="mt-1 text-xs text-emerald-400" role="status">
                  Email is available.
                </p>
              ) : null}
              {!fieldErrors.email && !emailConfirmMismatch && emailAvailState.status === "bad" ? (
                <p className="mt-1 text-xs text-rose-200" role="alert">
                  {emailAvailState.message}
                </p>
              ) : null}
              {!fieldErrors.email && !emailConfirmMismatch && emailAvailState.status === "taken" ? (
                <p className="mt-1 text-xs text-amber-200" role="alert">
                  {emailAvailState.message}{" "}
                  <Link to="/login" state={{ from: "/add-workspace" }} className="underline font-medium text-amber-100">
                    Sign in
                  </Link>
                  , then open{" "}
                  <Link to="/add-workspace" className="underline font-medium text-amber-100">
                    Add workspace
                  </Link>
                  .
                </p>
              ) : null}
            </div>
            <div>
              <label className="block text-sm text-slate-400 mb-1">Confirm email</label>
              <input
                type="email"
                value={confirmEmail}
                readOnly={publicWorkspaceEntry && intakeEmailLocked}
                onChange={(e) => {
                  if (publicWorkspaceEntry && intakeEmailLocked) return;
                  setConfirmEmail(e.target.value);
                  clearFieldError("confirmEmail");
                  clearFieldError("email");
                }}
                className={inputClass(Boolean(fieldErrors.confirmEmail) || emailConfirmMismatch)}
                placeholder="Re-enter the same email"
                autoComplete="email"
              />
              {fieldErrors.confirmEmail ? (
                <p className="mt-1 text-xs text-rose-200" role="alert">
                  {fieldErrors.confirmEmail}
                </p>
              ) : emailConfirmMismatch ? (
                <p className="mt-1 text-xs text-rose-200" role="alert">
                  Must match the email field above.
                </p>
              ) : null}
            </div>
              </>
            )}
              </section>
              <section aria-labelledby="owner-heading" className="space-y-3">
                <h2 id="owner-heading" className="text-sm font-semibold text-slate-200">Owner</h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-sm text-slate-400 mb-1">First name</label>
                <input
                  value={firstName}
                  onChange={(e) => {
                    setFirstName(e.target.value);
                    clearFieldError("firstName");
                  }}
                  className={inputClass(Boolean(fieldErrors.firstName))}
                  placeholder="First name"
                  autoComplete="given-name"
                />
              </div>

              <div>
                <label className="block text-sm text-slate-400 mb-1">Last name</label>
                <input
                  value={lastName}
                  onChange={(e) => {
                    setLastName(e.target.value);
                    clearFieldError("lastName");
                  }}
                  className={inputClass(Boolean(fieldErrors.lastName))}
                  placeholder="Last name"
                  autoComplete="family-name"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3">
              <div>
                <label htmlFor="mobilePhone" className="block text-sm text-slate-400 mb-1">Mobile phone</label>
                <input
                  id="mobilePhone"
                  value={mobilePhone}
                  onChange={(e) => {
                    setMobilePhone(e.target.value);
                    clearFieldError("mobilePhone");
                  }}
                  className={inputClass(Boolean(fieldErrors.mobilePhone) || mobileAvailState.status === "bad")}
                  placeholder="+1 555 123 4567"
                  autoComplete="tel"
                />
                {fieldErrors.mobilePhone ? (
                  <p className="mt-1 text-xs text-rose-200" role="alert">{fieldErrors.mobilePhone}</p>
                ) : mobileAvailState.status === "checking" ? (
                  <p className="mt-1 text-xs text-slate-400" role="status">Checking phone…</p>
                ) : mobileAvailState.status === "bad" ? (
                  <p className="mt-1 text-xs text-rose-200" role="alert">{mobileAvailState.message}</p>
                ) : null}
              </div>
              <div>
                <label htmlFor="workPhone" className="block text-sm text-slate-400 mb-1">Work phone</label>
                <input
                  id="workPhone"
                  value={workPhone}
                  onChange={(e) => {
                    setWorkPhone(e.target.value);
                    clearFieldError("workPhone");
                  }}
                  className={inputClass(Boolean(fieldErrors.workPhone) || workAvailState.status === "bad")}
                  placeholder="+1 555 123 4567"
                  autoComplete="tel"
                />
                {fieldErrors.workPhone ? (
                  <p className="mt-1 text-xs text-rose-200" role="alert">{fieldErrors.workPhone}</p>
                ) : workAvailState.status === "checking" ? (
                  <p className="mt-1 text-xs text-slate-400" role="status">Checking phone…</p>
                ) : workAvailState.status === "bad" ? (
                  <p className="mt-1 text-xs text-rose-200" role="alert">{workAvailState.message}</p>
                ) : null}
              </div>
              <p className="text-xs text-slate-500">
                Use the number you want us to contact. A company line is fine.
              </p>
            </div>

            <div>
              <label className="block text-sm text-slate-400 mb-1">Company name</label>
              <input
                value={companyName}
                readOnly
                className={inputClass(false)}
                autoComplete="organization"
              />
              <p className="mt-1 text-xs text-slate-500">
                Company address is optional and added later in company setup.
              </p>
            </div>
              </section>
            </div>

            <section aria-labelledby="owner-address-heading" className="space-y-2">
              <h2 id="owner-address-heading" className="text-sm font-semibold text-slate-200">Your address (owner)</h2>
              <p className="text-xs text-slate-500">
                Used for billing and your profile. Your company address is separate and optional.
              </p>
              <div>
                <label htmlFor="owner_street" className="block text-sm text-slate-400 mb-1">Street</label>
                <input
                  id="owner_street"
                  value={ownerAddr.street}
                  onChange={(e) => setAddrField("street", e.target.value)}
                  className={inputClass(Boolean(fieldErrors.addrStreet))}
                  placeholder="123 Main St"
                  autoComplete="address-line1"
                />
              </div>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <div>
                  <label htmlFor="owner_city" className="block text-sm text-slate-400 mb-1">City</label>
                  <input
                    id="owner_city"
                    value={ownerAddr.city}
                    onChange={(e) => setAddrField("city", e.target.value)}
                    className={inputClass(Boolean(fieldErrors.addrCity))}
                    autoComplete="address-level2"
                  />
                </div>
                <div>
                  <label htmlFor="owner_region" className="block text-sm text-slate-400 mb-1">{ownerPostal.regionLabel}</label>
                  <input
                    id="owner_region"
                    value={ownerAddr.region}
                    onChange={(e) => setAddrField("region", e.target.value)}
                    className={inputClass(Boolean(fieldErrors.addrRegion))}
                    placeholder={ownerAddr.country === "CA" ? "ON" : ownerAddr.country === "US" ? "NY" : ""}
                    autoComplete="address-level1"
                  />
                </div>
                <div>
                  <label htmlFor="owner_postal" className="block text-sm text-slate-400 mb-1">{ownerPostal.label}</label>
                  <input
                    id="owner_postal"
                    value={ownerAddr.postal}
                    onChange={(e) => setAddrField("postal", e.target.value)}
                    className={inputClass(Boolean(fieldErrors.addrPostal))}
                    placeholder={ownerPostal.placeholder}
                    autoComplete="postal-code"
                  />
                </div>
                <div>
                  <label htmlFor="owner_country" className="block text-sm text-slate-400 mb-1">Country</label>
                  <select
                    id="owner_country"
                    value={ownerAddr.country}
                    onChange={(e) => {
                      setCountryTouched(true);
                      setAddrField("country", e.target.value);
                    }}
                    className={inputClass(Boolean(fieldErrors.addrCountry))}
                    autoComplete="country"
                  >
                    <option value="">Select…</option>
                    <option value="CA">Canada</option>
                    <option value="US">United States</option>
                    {COUNTRIES.filter((c) => c.code !== "US" && c.code !== "CA").map((c) => (
                      <option key={c.code} value={c.code}>{c.name}</option>
                    ))}
                  </select>
                </div>
              </div>
              {["addrStreet", "addrCity", "addrRegion", "addrPostal", "addrCountry"]
                .map((k) => fieldErrors[k])
                .filter(Boolean)
                .slice(0, 1)
                .map((m) => (
                  <p key={m} className="text-xs text-rose-200" role="alert">{m}</p>
                ))}
            </section>

            <div className="flex flex-col gap-2 sm:flex-row sm:gap-6">
            <div className="flex items-start gap-3">
              <input
                id="accept_terms"
                type="checkbox"
                checked={acceptTerms}
                onChange={(e) => {
                  setAcceptTerms(e.target.checked);
                  clearFieldError("acceptTerms");
                }}
                className={`mt-1 h-4 w-4 rounded border-slate-700 bg-slate-950 ${
                  fieldErrors.acceptTerms ? "ring-2 ring-rose-500/70" : ""
                }`}
              />
              <label htmlFor="accept_terms" className="text-sm text-slate-300">
                I accept the terms and conditions
              </label>
            </div>

            <div className="flex items-start gap-3">
              <input
                id="is_owner"
                type="checkbox"
                checked={isOwnerOrAdmin}
                onChange={(e) => {
                  setIsOwnerOrAdmin(e.target.checked);
                  clearFieldError("isOwnerOrAdmin");
                }}
                className={`mt-1 h-4 w-4 rounded border-slate-700 bg-slate-950 ${
                  fieldErrors.isOwnerOrAdmin ? "ring-2 ring-rose-500/70" : ""
                }`}
              />
              <label htmlFor="is_owner" className="text-sm text-slate-300">
                I am the owner/admin for this company
              </label>
            </div>
            </div>

            <div className="flex gap-3">
              <button
                disabled={sendOtpDisabled}
                className="flex-1 rounded-lg bg-indigo-600 py-2 font-semibold hover:bg-indigo-500 disabled:opacity-60 disabled:cursor-not-allowed"
                type="submit"
              >
                {busy ? "Sending OTP…" : "Send OTP"}
              </button>
              <button
                type="button"
                className="flex-1 rounded-lg border border-slate-800 bg-slate-950/40 py-2 font-semibold text-slate-200 hover:bg-slate-900"
                onClick={() => setConfirmCancel(true)}
              >
                Cancel signup
              </button>
            </div>

            <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-1">
            <div className="text-xs text-slate-500">
              Plan:{" "}
              <select
                value={plan}
                onChange={(e) => setPlan(e.target.value)}
                className="ml-2 rounded-md bg-slate-950 border border-slate-800 px-2 py-1 text-xs outline-none focus:border-indigo-500"
                >
                  <option value="trial">Trial</option>
                  <option value="basic">Basic</option>
                  <option value="pro">Pro</option>
                  <option value="enterprise">Enterprise</option>
                </select>
            </div>
            <div className="text-sm text-slate-400">
              Already have a workspace?{" "}
              <button type="button" className="text-indigo-400 hover:underline" onClick={() => nav("/login")}>
                Login
              </button>
            </div>
            </div>
          </form>
        ) : (
          <form onSubmit={onVerifyOtp} className="mt-6 space-y-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300">
              <div>
                <span className="text-slate-500">Workspace:</span>{" "}
                <span className="text-slate-200">{normalizedSlug || "your-slug"}.truckerp.me</span>
              </div>
              <div>
                <span className="text-slate-500">Email:</span> <span className="text-slate-200">{email || "—"}</span>
              </div>
              {reservationExpiresAt ? (
                <div>
                  <span className="text-slate-500">Reservation expires:</span>{" "}
                  <span className="text-slate-200">
                    {new Date(reservationExpiresAt).toLocaleString()}
                  </span>
                </div>
              ) : null}
            </div>

            {isOtpEntryAllowed ? (
              <>
                <div>
                  <label className="block text-base text-slate-400 mb-1">OTP code</label>
                  <input
                    value={otp}
                    onChange={(e) => {
                      setOtp(e.target.value);
                      clearFieldError("otp");
                    }}
                    className={inputClass(Boolean(fieldErrors.otp))}
                    placeholder="123456"
                    autoComplete="one-time-code"
                  />
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-base text-slate-400 mb-1">Password</label>
                    <input
                      type="password"
                      value={password}
                      onChange={(e) => {
                        setPassword(e.target.value);
                        clearFieldError("password");
                      }}
                      className={inputClass(
                        Boolean(fieldErrors.password) ||
                          (password.length > 0 && !passwordValidation.valid) ||
                          breachCheckStatus === "breached"
                      )}
                      placeholder="••••••••"
                      autoComplete="new-password"
                      aria-invalid={
                        (password.length > 0 && !passwordValidation.valid) || breachCheckStatus === "breached"
                      }
                      aria-describedby="password-criteria password-error"
                    />
                    <p id="password-criteria" className="mt-1 text-xs text-slate-500">
                      At least {PASSWORD_MIN_LENGTH} characters (passphrases encouraged). No mandatory symbols or
                      numbers. We check strength and block passwords exposed in data breaches.
                    </p>
                    {breachCheckStatus === "checking" && (
                      <p className="mt-1 text-xs text-slate-400" role="status">
                        Checking whether this password has been exposed…
                      </p>
                    )}
                    {(fieldErrors.password ||
                      (password.length > 0 && !passwordValidation.valid) ||
                      breachCheckStatus === "breached") && (
                      <p id="password-error" className="mt-1 text-xs text-rose-200" role="alert">
                        {fieldErrors.password ||
                          (breachCheckStatus === "breached"
                            ? "This password has been exposed in a data breach. Choose a different one."
                            : passwordValidation.message)}
                      </p>
                    )}
                  </div>

                  <div>
                    <label className="block text-base text-slate-400 mb-1">Confirm password</label>
                    <input
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => {
                        setConfirmPassword(e.target.value);
                        clearFieldError("confirmPassword");
                      }}
                      className={inputClass(
                        Boolean(fieldErrors.confirmPassword) || (confirmPassword.length > 0 && !passwordsMatch)
                      )}
                      placeholder="••••••••"
                      autoComplete="new-password"
                      aria-invalid={confirmPassword.length > 0 && !passwordsMatch}
                    />
                    {((confirmPassword.length > 0 && !passwordsMatch) || fieldErrors.confirmPassword) && (
                      <p className="mt-1 text-xs text-rose-200" role="alert">
                        {fieldErrors.confirmPassword || "Passwords do not match."}
                      </p>
                    )}
                  </div>
                </div>

                <button
                  disabled={verifyDisabled}
                  className="w-full rounded-lg bg-indigo-600 py-2 font-semibold hover:bg-indigo-500 disabled:opacity-60"
                  type="submit"
                >
                  {busy ? "Verifying…" : "Verify & create workspace"}
                </button>
              </>
            ) : (
              <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300">
                <div className="text-slate-400">Email already verified.</div>
                <button
                  type="button"
                  className="mt-2 text-sm text-indigo-400 hover:underline"
                  onClick={onContinueAfterVerify}
                >
                  {attemptState === "PROVISIONED" ? "Go to setup" : "Continue setup"}
                </button>
              </div>
            )}

            <button
              type="button"
              className="w-full rounded-lg border border-slate-800 bg-slate-950/40 py-2 font-semibold text-slate-200 hover:bg-slate-900 disabled:opacity-60"
              onClick={onResendOtp}
              disabled={resendBusy}
            >
              {resendBusy ? "Resending…" : "Resend code"}
            </button>

            {polling || provisionError ? (
              <button
                type="button"
                className="w-full rounded-lg border border-slate-800 bg-slate-950/40 py-2 font-semibold text-slate-200 hover:bg-slate-900 disabled:opacity-60"
                onClick={onRetryProvisioning}
                disabled={retryBusy}
              >
                {retryBusy ? "Retrying…" : "Retry provisioning"}
              </button>
            ) : null}

            <button
              type="button"
              className="w-full rounded-lg border border-slate-800 bg-slate-950/40 py-2 font-semibold text-slate-200 hover:bg-slate-900"
              onClick={() => {
                setOtp("");
                setStep("signup");
                setServerMsg(null);
              }}
            >
              Back
            </button>

            <button
              type="button"
              className="w-full rounded-lg border border-rose-500/40 bg-rose-500/10 py-2 font-semibold text-rose-200 hover:bg-rose-500/20"
              onClick={() => setConfirmCancel(true)}
            >
              Cancel signup
            </button>
          </form>
        )}
      </div>
      {confirmCancel ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4" role="dialog" aria-modal="true" aria-labelledby="cancel-signup-title" data-testid="cancel-confirm">
          <div className="w-full max-w-sm rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-3">
            <h2 id="cancel-signup-title" className="text-lg font-semibold">Cancel this signup?</h2>
            <p className="text-sm text-slate-300 leading-relaxed">
              This signup attempt will be discarded: your entries and any pending verification code are cleared, and the link we emailed you for this attempt stops working. No company or account is deleted. You can start again at any time, even with the same email.
            </p>
            <div className="flex gap-2">
              <button type="button" autoFocus className="flex-1 rounded-lg border border-slate-700 py-2 text-sm font-semibold hover:bg-slate-800" onClick={() => setConfirmCancel(false)}>Keep signing up</button>
              <button type="button" className="flex-1 rounded-lg bg-rose-600 py-2 text-sm font-semibold text-white hover:bg-rose-500" onClick={() => void onCancelSignup()}>Discard signup</button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
