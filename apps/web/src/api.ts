import { TripAssignmentPartialError } from "@/dispatch/dispatchHomeAssignTrip";

const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";
const PUBLIC_API_BASE = import.meta.env.VITE_PUBLIC_API_BASE || "/api/v1/public";

export { API_BASE };

/** Tenant is resolved server-side from the request Host (workspace subdomain). Do not send X-Tenant-* from the browser. */
function withTenantHeaders(init?: RequestInit): RequestInit {
  const headers = new Headers(init?.headers as HeadersInit | undefined);
  return { ...init, headers, credentials: "include" };
}

export function fetchWithTenant(input: RequestInfo | URL, init?: RequestInit) {
  const url =
    typeof input === "string"
      ? input
      : input instanceof URL
        ? input.toString()
        : input instanceof Request
          ? input.url
          : String(input);
  const send = () =>
    fetch(input, withTenantHeaders(init)).catch((e) => {
      const reason = e instanceof Error ? e.message : String(e);
      throw new Error(`Network error calling ${url}: ${reason || "Failed to fetch"}`);
    });
  // The access cookie lasts 30 minutes. A 401 means nothing was done, so renew it once and send the same request again.
  // Sign-in routes answer 401 for their own reasons and are left alone.
  return send().then(async (res) => {
    if (res.status !== 401 || url.includes("/auth/")) return res;
    return (await renewSessionOnce()) ? send() : res;
  });
}

let renewal: Promise<boolean> | null = null;
/** Requests that fail together share one renewal. */
function renewSessionOnce(): Promise<boolean> {
  renewal ??= refreshSession()
    .catch(() => false)
    .finally(() => {
      renewal = null;
    });
  return renewal;
}

export function fetchPublic(input: RequestInfo | URL, init?: RequestInit) {
  const url =
    typeof input === "string"
      ? input
      : input instanceof URL
        ? input.toString()
        : input instanceof Request
          ? input.url
          : String(input);
  return fetch(input, { ...init, credentials: "include" }).catch((e) => {
    const reason = e instanceof Error ? e.message : String(e);
    throw new Error(`Network error calling ${url}: ${reason || "Failed to fetch"}`);
  });
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    const err = new Error(text || res.statusText);
    (err as Error & { status?: number }).status = res.status;
    throw err;
  }
  return res.json();
}

/** FastAPI returns `{ "detail": { ... } }` for HTTPException with a dict detail. */
export const LOAD_VERSION_CONFLICT = "LOAD_VERSION_CONFLICT" as const;

export type LoadVersionConflictDetail = {
  code: typeof LOAD_VERSION_CONFLICT;
  load_id: number;
  client_version: number;
  server_version: number | null;
  server_snapshot: Load | null;
};

export function parseLoadVersionConflict(err: unknown): LoadVersionConflictDetail | null {
  if (!(err instanceof Error) || !err.message) return null;
  try {
    const outer = JSON.parse(err.message) as { detail?: unknown };
    const d = outer.detail;
    if (d && typeof d === "object" && !Array.isArray(d)) {
      const rec = d as Record<string, unknown>;
      if (rec.code === LOAD_VERSION_CONFLICT) return d as LoadVersionConflictDetail;
    }
  } catch {
    return null;
  }
  return null;
}

export const LOAD_WORKSPACE_DRAFT_VERSION_CONFLICT = "LOAD_WORKSPACE_DRAFT_VERSION_CONFLICT" as const;

export type LoadWorkspaceDraftVersionConflictDetail = {
  code: typeof LOAD_WORKSPACE_DRAFT_VERSION_CONFLICT;
  draft_id: string;
  client_version: number;
  server_version: number | null;
};

export const REPARSE_MATCHES_OTHER_LOAD = "REPARSE_MATCHES_OTHER_LOAD" as const;

export function parseReparseOtherLoadMatch(
  err: unknown,
): { message: string; candidates: DuplicateLoadCandidate[] } | null {
  if (!(err instanceof Error) || !err.message) return null;
  try {
    const outer = JSON.parse(err.message) as { detail?: unknown };
    const d = outer.detail;
    if (d && typeof d === "object" && !Array.isArray(d)) {
      const rec = d as Record<string, unknown>;
      if (rec.code === REPARSE_MATCHES_OTHER_LOAD) {
        const message =
          typeof rec.message === "string"
            ? rec.message
            : "This PDF matches a different load. Nothing was changed.";
        const candidates = rec.candidates;
        if (!Array.isArray(candidates)) return null;
        return { message, candidates: candidates as DuplicateLoadCandidate[] };
      }
    }
  } catch {
    return null;
  }
  return null;
}

export function parseLoadWorkspaceDraftVersionConflict(
  err: unknown,
): LoadWorkspaceDraftVersionConflictDetail | null {
  if (!(err instanceof Error) || !err.message) return null;
  try {
    const outer = JSON.parse(err.message) as { detail?: unknown };
    const d = outer.detail;
    if (d && typeof d === "object" && !Array.isArray(d)) {
      const rec = d as Record<string, unknown>;
      if (rec.code === LOAD_WORKSPACE_DRAFT_VERSION_CONFLICT) {
        return d as LoadWorkspaceDraftVersionConflictDetail;
      }
    }
  } catch {
    return null;
  }
  return null;
}

export type LoadWorkspaceDraft = {
  id: string;
  tenant_id: number;
  concurrency_version: number;
  status: string;
  draft_schema_version: number;
  draft_json: Record<string, unknown>;
  source_channel: string;
  expires_at: string;
  created_by_platform_user_id: string | null;
  updated_by_platform_user_id: string | null;
  created_at: string;
  updated_at: string;
  pdf_upload_state?: string;
  pdf_filename?: string | null;
  pdf_sha256?: string | null;
  pdf_size_bytes?: number | null;
  accepted_parse_json?: Record<string, unknown> | null;
  accepted_parse_schema_version?: string | null;
  accepted_parse_pdf_sha256?: string | null;
  discarded_at?: string | null;
  discard_reason?: string | null;
};

export type LoadWorkspaceDraftPromoteResult = {
  draft: LoadWorkspaceDraft;
  load_id: number;
  trip_id?: number | null;
  idempotent_replay: boolean;
};

export async function createLoadWorkspaceDraft(payload?: {
  source_channel?: string;
  draft_json?: Record<string, unknown>;
}) {
  const res = await fetchWithTenant(`${API_BASE}/load-workspace-drafts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload ?? {}),
  });
  return handle<LoadWorkspaceDraft>(res);
}

export async function getLoadWorkspaceDraft(draftId: string) {
  const res = await fetchWithTenant(`${API_BASE}/load-workspace-drafts/${encodeURIComponent(draftId)}`);
  return handle<LoadWorkspaceDraft>(res);
}

export type LoadWorkspaceDraftListResult = {
  items: LoadWorkspaceDraft[];
  total: number;
  page: number;
  size: number;
};

export async function listLoadWorkspaceDrafts(params?: {
  status?: string;
  page?: number;
  size?: number;
}) {
  const url = new URL(`${API_BASE}/load-workspace-drafts`, window.location.origin);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.page != null) url.searchParams.set("page", String(params.page));
  if (params?.size != null) url.searchParams.set("size", String(params.size));
  const res = await fetchWithTenant(url.toString());
  return handle<LoadWorkspaceDraftListResult>(res);
}

export async function updateLoadWorkspaceDraft(
  draftId: string,
  payload: { expected_concurrency_version: number; draft_json: Record<string, unknown> },
) {
  const res = await fetchWithTenant(`${API_BASE}/load-workspace-drafts/${encodeURIComponent(draftId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<LoadWorkspaceDraft>(res);
}

export async function discardLoadWorkspaceDraft(
  draftId: string,
  payload?: { discard_reason?: string | null },
) {
  const res = await fetchWithTenant(
    `${API_BASE}/load-workspace-drafts/${encodeURIComponent(draftId)}/discard`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload ?? {}),
    },
  );
  return handle<LoadWorkspaceDraft>(res);
}

export async function promoteLoadWorkspaceDraft(
  draftId: string,
  payload: {
    expected_concurrency_version: number;
    promotion_idempotency_key: string;
    acknowledge_soft_rate_confirmation_duplicate?: boolean;
  },
) {
  const res = await fetchWithTenant(
    `${API_BASE}/load-workspace-drafts/${encodeURIComponent(draftId)}/promote`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return handle<LoadWorkspaceDraftPromoteResult>(res);
}

export async function getMe() {
  const res = await fetchWithTenant(`/api/v1/me`);
  return handle<Me>(res);
}

// ---- Public signup ----
export async function checkSlugAvailability(slug: string) {
  const url = new URL(`${PUBLIC_API_BASE}/check-slug-availability`, window.location.origin);
  url.searchParams.set("slug", slug);
  const res = await fetchPublic(url.toString().replace(window.location.origin, ""));
  if (res.status === 400) {
    const text = await res.text();
    throw new Error(text || "Invalid slug");
  }
  return handle<SlugAvailabilityResponse>(res);
}

export async function checkSignupEmailAvailability(email: string) {
  const url = new URL(`${PUBLIC_API_BASE}/check-signup-email`, window.location.origin);
  url.searchParams.set("email", email.trim());
  const res = await fetchPublic(url.toString().replace(window.location.origin, ""));
  if (res.status === 400) {
    const text = await res.text();
    throw new Error(text || "Invalid email");
  }
  return handle<SignupFieldAvailabilityResponse>(res);
}

/** Public workspace status (used on subdomain login + routing). Includes Turnstile site key when API is fully configured. */
export type PublicTenantStatus = {
  exists: boolean;
  slug: string;
  status?: string;
  db_status?: string;
  ready?: boolean;
  reason?: string;
  turnstile_site_key?: string | null;
};

export async function getTenantStatus(slug: string): Promise<PublicTenantStatus> {
  const url = new URL(`${PUBLIC_API_BASE}/tenant/${encodeURIComponent(slug)}`, window.location.origin);
  const res = await fetchPublic(url.toString().replace(window.location.origin, ""));
  if (!res.ok) {
    const text = await res.text();
    const err = new Error(text || res.statusText) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return res.json() as Promise<PublicTenantStatus>;
}

export async function checkSignupPhoneAvailability(phone: string) {
  const url = new URL(`${PUBLIC_API_BASE}/check-signup-phone`, window.location.origin);
  url.searchParams.set("phone", phone);
  const res = await fetchPublic(url.toString().replace(window.location.origin, ""));
  if (res.status === 400) {
    const text = await res.text();
    throw new Error(text || "Invalid phone");
  }
  return handle<SignupFieldAvailabilityResponse>(res);
}

export type WorkspaceIntakeSession = {
  selected_package_code: string;
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string;
  company_name: string;
};

export type WorkspaceIntakeConsumeResult = WorkspaceIntakeSession & { ok?: boolean };

export type WorkspaceIntakeEmailCheck = {
  /** Returning owner (owner decision 2026-12-14): company name + general status + sign-in link only; never billing, reasons or owner data. */
  outcome: "none" | "returning";
  companies?: { company: string; general_status: string; sign_in_url?: string | null; note?: string | null }[];
  support_email?: string | null;
  support_phone?: string | null;
  normalized_email: string;
};

export async function checkWorkspaceIntakeEmail(email: string): Promise<WorkspaceIntakeEmailCheck> {
  const q = encodeURIComponent(email.trim());
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake/check-email?email=${q}`);
  return handle<WorkspaceIntakeEmailCheck>(res);
}

export type RecoveredCompany = {
  tenant_id: number; company: string; workspace: string; plan: string | null; account_status: string; subscription_status: string;
  action: "sign_in" | "resume_setup" | "contact_support" | "request_reactivation"; action_label: string; message: string; login_url: string | null;
};
export type RecoveredCompanies = { first_name: string; email: string; companies: RecoveredCompany[]; support_email: string | null; support_phone: string | null };

export async function requestWorkspaceRecovery(email: string): Promise<{ ok: boolean; message: string }> {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake/recover`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email }) });
  return handle(res);
}
export async function loadRecoveredCompanies(token: string): Promise<RecoveredCompanies> {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake/recover/companies`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) });
  return handle(res);
}
export async function requestCompanyReactivation(token: string, tenantId: number): Promise<{ ok: boolean; message: string }> {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake/recover/request-reactivation`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, tenant_id: tenantId }) });
  return handle(res);
}

export async function submitWorkspaceIntake(payload: {
  first_name: string;
  last_name: string;
  company_name: string;
  email: string;
  confirm_email: string;
  phone_number: string;
  selected_package_code: string;
}) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<{ ok: boolean; message?: string }>(res);
}

export async function consumeWorkspaceIntakeToken(intake_token: string) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake/consume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ intake_token }),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Invalid or expired link";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string }) : null;
      if (json?.detail) message = String(json.detail);
    } catch {
      /* use default */
    }
    throw new Error(message);
  }
  return handle<WorkspaceIntakeConsumeResult>(res);
}

export async function getWorkspaceIntakeSession(): Promise<WorkspaceIntakeSession | null> {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/workspace-intake/session`);
  if (res.status === 401) return null;
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || "Session check failed");
  }
  return handle<WorkspaceIntakeSession>(res);
}

/** Is there a valid signed wi_draft cookie (HttpOnly, so only the server can tell)? Nothing is written. */
export async function getSignupDraft(): Promise<{ active: boolean; email?: string; workspace_slug?: string }> {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/signup/draft`);
  return handle<{ active: boolean; email?: string; workspace_slug?: string }>(res);
}

export async function signup(payload: SignupPayload) {
  // Company name comes from the intake cookie; the address is the OWNER's (the company address is optional, in company setup). Only key rename: slug → workspace_slug.
  const body = {
    workspace_slug: payload.slug,
    email: payload.email.trim(),
    first_name: payload.first_name.trim(),
    last_name: payload.last_name.trim(),
    mobile_phone: payload.mobile_phone.trim() || null,
    work_phone: payload.work_phone.trim() || null,
    address: {
      street: payload.address.street,
      city: payload.address.city,
      region: payload.address.region,
      postal_code: payload.address.postal,
      country: payload.address.country,
    },
  };
  const res = await fetchPublic(`${PUBLIC_API_BASE}/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Signup failed";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string | Array<{ msg?: string }> }) : null;
      if (json?.detail) {
        message = Array.isArray(json.detail)
          ? (json.detail as Array<{ msg?: string }>).map((d) => d?.msg ?? "").filter(Boolean).join(". ") || "Validation failed"
          : String(json.detail);
      }
    } catch {
      /* use default */
    }
    const err = new Error(message);
    (err as Error & { status?: number }).status = res.status;
    throw err;
  }
  return handle<SignupResponse>(res);
}

export type CreateWorkspacePayload = {
  workspace_slug: string;
  company_legal_name: string;
  first_name: string;
  last_name: string;
  mobile_phone: string;
  work_phone: string;
  address: SignupAddress;
};

/** Authenticated: new tenant from platform (cookies / JWT). No tenant header required. */
export async function createWorkspace(payload: CreateWorkspacePayload) {
  const res = await fetchPublic(`${API_BASE}/auth/workspaces`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Could not create workspace";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string | Array<{ msg?: string }> }) : null;
      if (json?.detail) {
        message = Array.isArray(json.detail)
          ? (json.detail as Array<{ msg?: string }>).map((d) => d?.msg ?? "").filter(Boolean).join(". ") || message
          : String(json.detail);
      }
    } catch {
      /* use default */
    }
    throw new Error(message);
  }
  return handle<
    VerifyOtpResponse & {
      verified?: boolean;
      tenant_id?: number;
      slug?: string;
    }
  >(res);
}

export async function verifyOtp(payload: VerifyOtpRequest) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/verify-otp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const raw = await handle<
    | VerifyOtpResponse
    | {
        verified?: boolean;
        message: string;
        requires_company_setup: boolean;
        workspace_url: string;
        tenant_id?: number;
        slug?: string;
      }
  >(res);
  const success = (raw as any).success ?? (raw as any).verified ?? false;
  return {
    success: Boolean(success),
    message: raw.message,
    requires_company_setup: raw.requires_company_setup,
    workspace_url: raw.workspace_url,
    company_setup_url: (raw as any).company_setup_url ?? raw.workspace_url,
    dashboard_url: (raw as any).dashboard_url,
    tenant_id: (raw as any).tenant_id,
    slug: (raw as any).slug,
  } as VerifyOtpResponse;
}

export async function resendOtp(payload: { email: string }) {
  // The signed wi_draft cookie (set by /signup) identifies the draft; no signup id.
  const res = await fetchPublic(`${PUBLIC_API_BASE}/resend-otp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: payload.email }),
  });
  return handle<{ ok: boolean; message: string; debug_otp?: string | null }>(res);
}

export async function getSignupStatus(_attemptId: string) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/signup-status?attempt_id=${encodeURIComponent(_attemptId)}`);
  if (res.status === 404) return null;
  return handle<{ state?: string; db_status?: string; slug?: string; setup_url?: string }>(res);
}

export async function resumeSignup(payload: { email: string; slug: string }) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/resume-signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<{
    attempt_id?: string;
    slug?: string;
    first_name?: string;
    last_name?: string;
    company_name?: string;
    phone?: string;
    country?: string;
    plan?: string;
    reservation_expires_at?: string;
    state?: string;
  }>(res);
}

export async function changeSignupSlug(payload: { attempt_id: string; new_slug: string }) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/change-signup-slug`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<{ slug?: string; reservation_expires_at?: string }>(res);
}

export async function retryProvisioning(payload: { attempt_id: string }) {
  const res = await fetchPublic(`${PUBLIC_API_BASE}/retry-provisioning`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<{ company_setup_url?: string }>(res);
}

export async function cancelSignup() {
  // Clears the signup cookies and deletes this email's pending OTP row (server reads the wi_draft cookie).
  const res = await fetchPublic(`${PUBLIC_API_BASE}/cancel-signup`, { method: "POST" });
  if (!res.ok) {
    const text = await res.text();
    let message = text || "Cancel failed";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string }) : null;
      if (json?.detail) message = String(json.detail);
    } catch {
      /* keep raw */
    }
    throw new Error(message);
  }
}

export type SetupPrefillResponse = {
  prefill: {
    company_name?: string;
    company_legal_name?: string;
    country?: string;
    owner_name?: string;
    owner_email?: string;
    address?: { street?: string; city?: string; region?: string; postal?: string; country?: string };
    usdot_number?: string | null;
    mc_number?: string | null;
    cvor_number?: string | null;
    hst_number?: string | null;
    operator_license?: string | null;
    company_phone?: string | null;
  };
  required_remaining_fields: string[];
  country?: string | null;
};

export type OwnerAddress = { street: string; city: string; region: string; postal: string; country: string };

export async function getOwnerAddress() {
  const res = await fetchWithTenant(`/api/v1/me/owner-address`);
  return handle<OwnerAddress>(res);
}

export async function getSetupPrefill() {
  const res = await fetchWithTenant(`${API_BASE}/public/company-setup/prefill`);
  return handle<SetupPrefillResponse>(res);
}

export async function companySetup(payload: CompanySetupRequest) {
  const res = await fetchWithTenant(`${API_BASE}/public/company-setup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<CompanySetupResponse>(res);
}

export type SetupTenantPayload = {
  address?: { street: string; city: string; region: string; postal: string; country: string };
  company_phone?: string;
  company_email?: string;
  dot_number?: string;
  mc_number?: string;
  cvor_number?: string;
  hst_number?: string;
  operator_license?: string;
  save_for_later?: boolean;
};

export async function setupTenant(payload: SetupTenantPayload) {
  const req: CompanySetupRequest = {
    address: payload.address,
    company_phone: payload.company_phone, // "" clears the saved number; undefined leaves it
    company_email: payload.company_email,
    usdot_number: payload.dot_number || undefined,
    mc_number: payload.mc_number || undefined,
    cvor_number: payload.cvor_number || undefined,
    operator_license: payload.operator_license || undefined,
    hst_number: payload.hst_number || undefined,
    save_for_later: payload.save_for_later || false,
  };
  return companySetup(req);
}

export async function uploadW9(file: File) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/public/company-setup/w9-upload`, {
    method: "POST",
    body: form,
  });
  return handle<UploadedFileResponse>(res);
}

export async function refreshSession() {
  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (res.status === 401) return false;
  if (!res.ok) return false;
  return true;
}

export type CompanyProfileFromMe = {
  legal_name: string;
  address: { street: string; city: string; region: string; postal: string; country: string };
};

export async function getAuthMe() {
  const res = await fetchWithTenant(`${API_BASE}/auth/me`);
  return handle<{
    user_id: number | string;
    tenant_local_user_id?: number | null;
    tenant_auth_mode?: string | null;
    email: string;
    first_name: string;
    last_name: string;
    tenant_id: number;
    tenant_slug: string;
    tenant_name?: string;
    role?: string | null;
    email_verified?: boolean;
    requires_account_setup?: boolean;
    account_setup_missing?: string[];
    country_code?: string | null;
    company_profile?: CompanyProfileFromMe | null;
  }>(res);
}

export async function logout() {
  const res = await fetch(`${API_BASE}/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || "Logout failed");
  }
  return true;
}

/** Backend signals Turnstile must be satisfied before password check (after failed-attempt streak). */
export class LoginVerificationRequiredError extends Error {
  override readonly name = "LoginVerificationRequiredError";
  constructor() {
    super("Additional verification required.");
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

/** Backend requires email OTP step-up after password; body includes login_challenge_id only (with detail). */
export class LoginStepUpRequiredError extends Error {
  override readonly name = "LoginStepUpRequiredError";
  readonly loginChallengeId: string;
  /** True when admin/platform cleared a sign-in block; next step is email verification. */
  readonly afterSignInUnlock: boolean;
  constructor(loginChallengeId: string, afterSignInUnlock = false) {
    super("Additional verification required.");
    this.loginChallengeId = loginChallengeId;
    this.afterSignInUnlock = afterSignInUnlock;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

const LOGIN_VERIFICATION_DETAIL = "Additional verification required.";

/** POST /auth/login returned 429 with retry_after_seconds (sign-in rate limit). */
export class LoginRateLimitedError extends Error {
  override readonly name = "LoginRateLimitedError";
  readonly retryAfterSeconds: number;
  readonly retryAt: string;
  constructor(message: string, retryAfterSeconds: number, retryAt: string) {
    super(message);
    this.retryAfterSeconds = retryAfterSeconds;
    this.retryAt = retryAt;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

function throwLoginHttpError(status: number, message: string): never {
  const err = new Error(message) as Error & { status?: number };
  err.status = status;
  throw err;
}

export async function login(payload: {
  email: string;
  password: string;
  turnstile_token?: string | null;
  login_challenge_id?: string | null;
  /** If true, API may set device-trust cookie after success. Default: omit (false on server). */
  trust_this_device?: boolean;
}) {
  const body: Record<string, string | boolean> = { email: payload.email, password: payload.password };
  if (payload.turnstile_token) body.turnstile_token = payload.turnstile_token;
  if (payload.login_challenge_id) body.login_challenge_id = payload.login_challenge_id;
  if (payload.trust_this_device === true) body.trust_this_device = true;
  if (payload.trust_this_device === false) body.trust_this_device = false;
  const res = await fetchWithTenant(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    // Avoid attributing 5xx / HTML bodies to invalid credentials; authErrorToMessage maps 5xx separately.
    let message = res.status === 401 ? "Invalid email or password" : "";
    try {
      const json = text ? (JSON.parse(text) as Record<string, unknown>) : null;
      if (res.status === 429 && json && typeof json.detail === "object" && json.detail !== null) {
        const inner = json.detail as Record<string, unknown>;
        if (typeof inner.retry_after_seconds === "number") {
          const msg =
            typeof inner.detail === "string"
              ? inner.detail
              : "Too many sign-in attempts. Please wait before trying again.";
          const retryAt = typeof inner.retry_at === "string" ? inner.retry_at : "";
          throw new LoginRateLimitedError(msg, Math.max(1, Math.floor(inner.retry_after_seconds)), retryAt);
        }
      }
      if (res.status === 403 && json?.detail === LOGIN_VERIFICATION_DETAIL) {
        const cid = json.login_challenge_id;
        if (typeof cid === "string" && cid.length === 36) {
          const afterUnlock = json.after_sign_in_unlock === true;
          throw new LoginStepUpRequiredError(cid, afterUnlock);
        }
        throw new LoginVerificationRequiredError();
      }
      if (typeof json?.detail === "string") message = json.detail;
    } catch (e) {
      if (e instanceof LoginVerificationRequiredError) throw e;
      if (e instanceof LoginStepUpRequiredError) throw e;
      if (e instanceof LoginRateLimitedError) throw e;
    }
    throwLoginHttpError(res.status, message);
  }
  return handle<{ ok: boolean; workspace_url?: string; familiar_device?: boolean }>(res);
}

export async function loginStepUpIssue(payload: { login_challenge_id: string }) {
  const res = await fetchWithTenant(`${API_BASE}/auth/login-step-up/issue`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Something went wrong. Please try again.";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string }) : null;
      if (json?.detail) message = json.detail;
    } catch {
      /* use default */
    }
    throwLoginHttpError(res.status, message);
  }
  return handle<{ ok: boolean; message?: string }>(res);
}

export async function loginStepUpVerify(payload: { login_challenge_id: string; otp: string }) {
  const res = await fetchWithTenant(`${API_BASE}/auth/login-step-up/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ login_challenge_id: payload.login_challenge_id, otp: payload.otp.trim() }),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Invalid email or password";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string }) : null;
      if (json?.detail) message = json.detail;
    } catch {
      /* use default */
    }
    throwLoginHttpError(res.status, message);
  }
  return handle<{ ok: boolean }>(res);
}

/** Request password reset email (no tenant required). */
export async function forgotPassword(payload: { email: string }) {
  const res = await fetchPublic(`${API_BASE}/auth/forgot-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Something went wrong. Please try again.";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string }) : null;
      if (json?.detail) {
        message = json.detail;
        if (res.status === 403 && (json.detail.toLowerCase().includes("tenant not found") || json.detail.includes("not found in registry"))) {
          message = "This workspace doesn't exist. Check the URL or use the link from your sign-up email.";
        }
      }
    } catch {
      /* use default */
    }
    throw new Error(message);
  }
  return handle<{ ok: boolean; message: string; sent?: boolean }>(res);
}

/** Set new password with token from reset email (no tenant required). */
export type DispatchNumberingState = {
  trip_number_prefix: string | null;
  prefix_locked: boolean;
};

export async function getDispatchNumbering() {
  const res = await fetchWithTenant(`${API_BASE}/admin/dispatch-numbering`);
  return handle<DispatchNumberingState>(res);
}

export async function putDispatchNumbering(payload: { trip_number_prefix: string }) {
  const res = await fetchWithTenant(`${API_BASE}/admin/dispatch-numbering`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<DispatchNumberingState>(res);
}

export type BrokerIntakeSettings = {
  broker_auto_create_from_global: boolean;
};

export async function getBrokerIntakeSettings() {
  const res = await fetchWithTenant(`${API_BASE}/admin/broker-intake-settings`);
  return handle<BrokerIntakeSettings>(res);
}

export async function patchBrokerIntakeSettings(payload: BrokerIntakeSettings) {
  const res = await fetchWithTenant(`${API_BASE}/admin/broker-intake-settings`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<BrokerIntakeSettings>(res);
}

export async function resetPassword(payload: { token: string; new_password: string }) {
  const res = await fetchPublic(`${API_BASE}/auth/reset-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    let message = "Invalid or expired link. Please request a new password reset.";
    try {
      const json = text ? (JSON.parse(text) as { detail?: string }) : null;
      if (json?.detail) message = json.detail;
    } catch {
      /* use default */
    }
    throw new Error(message);
  }
  return handle<{ ok: boolean; message: string }>(res);
}

// ---- Loads, Brokers, Dashboard ----
export async function getDashboardSummary() {
  const res = await fetchWithTenant(`${API_BASE}/dashboard/summary`);
  return handle<DashboardSummary>(res);
}

export async function listLoads(params: {
  status?: string[];
  person_id?: number;
  broker_id?: number;
  truck_id?: number;
  trailer_id?: number;
  pickup_start?: string;
  pickup_end?: string;
  search?: string;
  page?: number;
  size?: number;
  dispatch_unassigned?: boolean;
} = {}) {
  const url = new URL(`${API_BASE}/loads`, window.location.origin);
  if (params.dispatch_unassigned) url.searchParams.set("dispatch_unassigned", "true");
  if (params.status) params.status.forEach((s) => url.searchParams.append("status", s));
  if (params.person_id) url.searchParams.set("person_id", String(params.person_id));
  if (params.broker_id) url.searchParams.set("broker_id", String(params.broker_id));
  if (params.truck_id) url.searchParams.set("truck_id", String(params.truck_id));
  if (params.trailer_id) url.searchParams.set("trailer_id", String(params.trailer_id));
  if (params.pickup_start) url.searchParams.set("pickup_start", params.pickup_start);
  if (params.pickup_end) url.searchParams.set("pickup_end", params.pickup_end);
  if (params.search && params.search.trim()) url.searchParams.set("search", params.search.trim());
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<Load>>(res);
}

export async function getLoad(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/loads/${id}`);
  return handle<Load>(res);
}

/** Read-only trip container (operational) — members from trip_loads. */
export type TripMemberLoad = {
  trip_load_id: number;
  load_id: number;
  status_within_trip: string;
  sequence_hint: number | null;
  added_at: string;
  completed_at?: string | null;
  removed_at: string | null;
  load_number: string;
  broker_name_snapshot?: string | null;
  broker_load_reference?: string | null;
  commodity?: string | null;
  rate?: number | null;
  currency?: "CAD" | "USD" | null;
  customer_rate?: number | null;
  stop_route_summary?: string | null;
};

/** OPEN membership: planned|active and both terminal timestamps null. */
export function isOpenTripMembership(m: {
  status_within_trip?: string | null;
  completed_at?: string | null;
  removed_at?: string | null;
}): boolean {
  const st = (m.status_within_trip || "").toLowerCase();
  return (
    (st === "planned" || st === "active") &&
    m.completed_at == null &&
    m.removed_at == null
  );
}

export type TripDetail = {
  id: number;
  tenant_id: number;
  trip_number: string;
  status: string;
  job_type: string;
  person_id?: number | null;
  driver?: {
    id: number;
    first_name: string;
    last_name: string;
    phone?: string | null;
    email?: string | null;
  } | null;
  truck_id?: number | null;
  truck?: { id: number; unit_number: string } | null;
  trailer_id?: number | null;
  trailer?: { id: number; unit_number: string; trailer_type?: string | null } | null;
  assigned_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  planned_start_at?: string | null;
  expected_completion_at?: string | null;
  movement_origin?: string | null;
  movement_destination?: string | null;
  created_at: string;
  updated_at: string;
  legacy_dispatch_trip_id?: number | null;
  member_loads: TripMemberLoad[];
};

export async function getTrip(tripId: number) {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}`);
  return handle<TripDetail>(res);
}

export type TripListItem = {
  id: number;
  trip_number: string;
  status: string;
  job_type: string;
  person_id?: number | null;
  driver?: TripDetail["driver"];
  truck_id?: number | null;
  truck?: { id: number; unit_number: string } | null;
  trailer_id?: number | null;
  trailer?: { id: number; unit_number: string; trailer_type?: string | null } | null;
  assigned_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  planned_start_at?: string | null;
  expected_completion_at?: string | null;
  movement_origin?: string | null;
  movement_destination?: string | null;
  created_at: string;
  updated_at: string;
  member_load_count: number;
  first_member?: {
    load_number: string;
    broker_name_snapshot?: string | null;
    broker_load_reference?: string | null;
    stop_route_summary?: string | null;
  } | null;
};

export async function listTrips(params: { search?: string; status?: string; page?: number; size?: number } = {}) {
  const url = new URL(`${API_BASE}/trips`, window.location.origin);
  if (params.search?.trim()) url.searchParams.set("search", params.search.trim());
  if (params.status?.trim()) url.searchParams.set("status", params.status.trim());
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<TripListItem>>(res);
}

/** POST /trips — create planned trip container; mirrors CreatePlannedTripBody on the API. */
export type CreatePlannedTripBody = {
  status?: string | null;
  job_type?: string | null;
  person_id?: number | null;
  truck_id?: number | null;
  trailer_id?: number | null;
  load_ids?: number[];
  planned_start_at?: string | null;
  expected_completion_at?: string | null;
  movement_origin?: string | null;
  movement_destination?: string | null;
};

export async function createPlannedTrip(body: CreatePlannedTripBody): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

export type FutureMovementPlanLine = {
  id?: number;
  load_id: number;
  sequence_hint?: number | null;
  inbound_trip_id?: number | null;
  load_number?: string | null;
};

export type FutureMovementPlan = {
  id: number;
  tenant_id: number;
  status: string;
  origin_kind: string;
  pickup_terminal_id?: number | null;
  planned_start_at?: string | null;
  expected_completion_at?: string | null;
  person_id?: number | null;
  truck_id?: number | null;
  trailer_id?: number | null;
  converted_trip_id?: number | null;
  converted_trip_number?: string | null;
  notes?: string | null;
  concurrency_version: number;
  created_at: string;
  updated_at: string;
  lines: FutureMovementPlanLine[];
};

export type FutureMovementPlanCreateBody = {
  origin_kind?: string;
  pickup_terminal_id?: number | null;
  planned_start_at?: string | null;
  expected_completion_at?: string | null;
  person_id?: number | null;
  truck_id?: number | null;
  trailer_id?: number | null;
  notes?: string | null;
  lines: { load_id: number; sequence_hint?: number | null; inbound_trip_id?: number | null }[];
};

export type FutureMovementPlanUpdateBody = {
  pickup_terminal_id?: number | null;
  planned_start_at?: string | null;
  expected_completion_at?: string | null;
  person_id?: number | null;
  truck_id?: number | null;
  trailer_id?: number | null;
  notes?: string | null;
  lines?: { load_id: number; sequence_hint?: number | null; inbound_trip_id?: number | null }[];
  concurrency_version: number;
};

export type FutureMovementConvertBody = {
  person_id: number;
  truck_id?: number | null;
  trailer_id?: number | null;
  conversion_idempotency_key?: string | null;
  concurrency_version: number;
};

export async function listFutureMovementPlans(params?: {
  status?: string;
  page?: number;
  size?: number;
}): Promise<{ items: FutureMovementPlan[]; page: number; size: number; total: number }> {
  const url = new URL(`${API_BASE}/future-movement-plans`, window.location.origin);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.size) url.searchParams.set("size", String(params.size));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle(res);
}

export async function getFutureMovementPlan(planId: number): Promise<FutureMovementPlan> {
  const res = await fetchWithTenant(`${API_BASE}/future-movement-plans/${planId}`);
  return handle<FutureMovementPlan>(res);
}

export async function createFutureMovementPlan(
  body: FutureMovementPlanCreateBody,
): Promise<FutureMovementPlan> {
  const res = await fetchWithTenant(`${API_BASE}/future-movement-plans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<FutureMovementPlan>(res);
}

export async function updateFutureMovementPlan(
  planId: number,
  body: FutureMovementPlanUpdateBody,
): Promise<FutureMovementPlan> {
  const res = await fetchWithTenant(`${API_BASE}/future-movement-plans/${planId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<FutureMovementPlan>(res);
}

export async function cancelFutureMovementPlan(
  planId: number,
  concurrency_version: number,
): Promise<FutureMovementPlan> {
  const res = await fetchWithTenant(`${API_BASE}/future-movement-plans/${planId}/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ concurrency_version }),
  });
  return handle<FutureMovementPlan>(res);
}

export async function convertFutureMovementPlan(
  planId: number,
  body: FutureMovementConvertBody,
): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/future-movement-plans/${planId}/convert`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

export async function fetchTerminalPoolLoadsForFmp(
  terminalId: number,
): Promise<{ load_id: number; load_number?: string | null }[]> {
  const url = new URL(`${API_BASE}/future-movement-plans/terminal-pool-loads`, window.location.origin);
  url.searchParams.set("terminal_id", String(terminalId));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  const body = await handle<{ items: { load_id: number; load_number?: string | null }[] }>(res);
  return body.items || [];
}

export async function recordYardDropInstruction(
  loadId: number,
  body: { inbound_trip_id: number; terminal_id: number; notes?: string | null },
): Promise<unknown> {
  const res = await fetchWithTenant(
    `${API_BASE}/future-movement-plans/loads/${loadId}/yard-drop-instruction`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return handle(res);
}

/** POST /trips/{id}/loads — attach an existing load to the trip container. */
export type AddTripLoadBody = {
  load_id: number;
  sequence_hint?: number | null;
};

export async function addLoadToTrip(tripId: number, body: AddTripLoadBody): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/loads`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

/** POST /trips/{id}/loads/{loadId}/remove — soft-remove membership; no body. */
export async function removeLoadFromTrip(tripId: number, loadId: number): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/loads/${loadId}/remove`, {
    method: "POST",
  });
  return handle<TripDetail>(res);
}

/** POST /api/v1/trips/{id}/cancel — cancel planned trip container; no body. */
export async function cancelTrip(tripId: number): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/cancel`, {
    method: "POST",
  });
  return handle<TripDetail>(res);
}


/** POST /api/v1/trips/{id}/execution-signal — Decision 7: start execution from accepted signal. */
export type TripExecutionSignalBody = {
  source: "dispatcher_manual" | "driver_app";
  reason_note?: string | null;
  signal_at?: string | null;
};

export type StopExecutionBody = {
  source: "dispatcher_manual" | "driver_app";
  occurred_at?: string | null;
  notes?: string | null;
};

export type StopExecutionResult = {
  trip_id: number;
  load_id: number;
  stop_id: number;
  stop_type: string;
  arrived_at: string | null;
  departed_at: string | null;
  replayed: boolean;
  load_status: string;
  trip_status: string;
  membership_status_within_trip: string;
};

async function postStopExecution<T>(
  tripId: number,
  loadId: number,
  stopId: number,
  kind: "arrival" | "departure" | "unloading-started" | "unloading-completed",
  body: StopExecutionBody,
): Promise<T> {
  const res = await fetchWithTenant(
    `${API_BASE}/trips/${tripId}/loads/${loadId}/stops/${stopId}/${kind}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return handle<T>(res);
}

export function recordStopArrival(
  tripId: number,
  loadId: number,
  stopId: number,
  body: StopExecutionBody,
): Promise<StopExecutionResult> {
  return postStopExecution<StopExecutionResult>(tripId, loadId, stopId, "arrival", body);
}

export function recordStopDeparture(
  tripId: number,
  loadId: number,
  stopId: number,
  body: StopExecutionBody,
): Promise<StopExecutionResult> {
  return postStopExecution<StopExecutionResult>(tripId, loadId, stopId, "departure", body);
}

export type UnloadingExecutionResult = StopExecutionResult & {
  unloading_started_at: string | null;
  unloading_completed_at: string | null;
};

export function recordUnloadingStarted(
  tripId: number,
  loadId: number,
  stopId: number,
  body: StopExecutionBody,
): Promise<UnloadingExecutionResult> {
  return postStopExecution<UnloadingExecutionResult>(tripId, loadId, stopId, "unloading-started", body);
}

export function recordUnloadingCompleted(
  tripId: number,
  loadId: number,
  stopId: number,
  body: StopExecutionBody,
): Promise<UnloadingExecutionResult> {
  return postStopExecution<UnloadingExecutionResult>(tripId, loadId, stopId, "unloading-completed", body);
}

export async function postTripExecutionSignal(tripId: number, body: TripExecutionSignalBody): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/execution-signal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

/** POST /api/v1/trips/{id}/complete — close the Trip only. Does not change Load.status. */
export async function completeTrip(tripId: number): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/complete`, { method: "POST" });
  return handle<TripDetail>(res);
}

/** @deprecated Use completeTrip — Trip Workspace execution section alias. */
export const completeTripContainer = completeTrip;

export type LoadCustodySnapshot = {
  load_id: number;
  custody_owner: string;
  custody_trip_id?: number | null;
  custody_terminal_id?: number | null;
  custody_placement: string;
  custody_trailer_id?: number | null;
  custody_since_at?: string | null;
  last_custody_event_id?: number | null;
};

export async function getLoadCustody(loadId: number): Promise<LoadCustodySnapshot> {
  const res = await fetchWithTenant(`${API_BASE}/loads/${loadId}/custody`);
  return handle<LoadCustodySnapshot>(res);
}

/** @deprecated Use getLoadCustody — Trip Workspace execution section alias. */
export const getLoadCustodySnapshot = getLoadCustody;

export type TerminalOption = {
  id: number;
  name: string;
  is_active: boolean;
  street?: string | null;
  city?: string | null;
  state_or_province?: string | null;
  postal_code?: string | null;
  country?: string | null;
  created_at?: string;
};

export type TerminalCreateInput = {
  name: string;
  street?: string;
  city?: string;
  state_or_province?: string;
  postal_code?: string;
  country?: string;
};

export async function createTerminal(input: TerminalCreateInput): Promise<TerminalOption> {
  const res = await fetchWithTenant(`${API_BASE}/terminals`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return handle<TerminalOption>(res);
}

/** Trip Workspace execution UI alias for terminal picker rows. */
export type TerminalRow = TerminalOption;

export async function listTerminals(): Promise<{ items: TerminalOption[] }> {
  const res = await fetchWithTenant(`${API_BASE}/terminals?active_only=true`);
  return handle<{ items: TerminalOption[] }>(res);
}

export type CustodyTransitionResult = {
  load_id: number;
  trip_id: number;
  trip_status: string;
  load_status: string;
  membership_status_within_trip: string;
  active_trip_id?: number | null;
  snapshot: LoadCustodySnapshot;
  replayed?: boolean;
};

export async function acceptLoadCustody(
  tripId: number,
  loadId: number,
  body: { notes?: string | null } = {},
): Promise<CustodyTransitionResult> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/loads/${loadId}/accept-custody`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<CustodyTransitionResult>(res);
}

export const acceptTripLoadCustody = acceptLoadCustody;

export async function takeLoadCustody(
  tripId: number,
  loadId: number,
  body: { notes?: string | null } = {},
): Promise<CustodyTransitionResult> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/loads/${loadId}/take-custody`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<CustodyTransitionResult>(res);
}

export const takeTripLoadCustody = takeLoadCustody;

export type YardHandoffPayload = {
  terminal_id: number;
  placement: "on_trailer" | "staged";
  trailer_id?: number | null;
  notes?: string | null;
};

export async function yardHandoffLoad(
  tripId: number,
  loadId: number,
  body: YardHandoffPayload,
): Promise<CustodyTransitionResult> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/loads/${loadId}/yard-handoff`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<CustodyTransitionResult>(res);
}

export const yardHandoffTripLoadCustody = yardHandoffLoad;

export type FinalDeliveryPayload = {
  occurred_at?: string | null;
  notes?: string | null;
  idempotency_key?: string | null;
};

export async function finalDeliveryLoad(
  tripId: number,
  loadId: number,
  body: FinalDeliveryPayload = {},
): Promise<CustodyTransitionResult> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/loads/${loadId}/final-delivery`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<CustodyTransitionResult>(res);
}

export const finalDeliveryTripLoadCustody = finalDeliveryLoad;

/** PUT /api/v1/trips/{id}/assignment — Decision 14A: driver/truck/trailer only (all keys required; null clears). */
export type TripAssignmentPayload = {
  person_id: number | null;
  truck_id: number | null;
  trailer_id: number | null;
  dispatcher_operational_override?: {
    reason: string;
    conflict_keys: string[];
  } | null;
};

export async function updateTripAssignment(tripId: number, body: TripAssignmentPayload): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/assignment`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

/** PUT /api/v1/trips/{id}/schedule — COMMIT 4a: scheduling bounds only (both keys required; null clears). */
export type TripSchedulePayload = {
  planned_start_at: string | null;
  expected_completion_at: string | null;
};

export async function updateTripSchedule(tripId: number, body: TripSchedulePayload): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/schedule`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

/** PUT /api/v1/trips/{id}/movement-plan — Dispatch CP3 operational route + schedule. */
export type TripMovementPlanPayload = {
  movement_origin: string | null;
  movement_destination: string | null;
  planned_start_at: string | null;
  expected_completion_at: string | null;
};

export async function updateTripMovementPlan(
  tripId: number,
  body: TripMovementPlanPayload,
): Promise<TripDetail> {
  const res = await fetchWithTenant(`${API_BASE}/trips/${tripId}/movement-plan`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<TripDetail>(res);
}

export async function createLoad(payload: LoadWritePayload) {
  const res = await fetchWithTenant(`${API_BASE}/loads`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Load>(res);
}

export type LoadDocumentParseReference = {
  kind: string;
  value: string;
  label?: string | null;
  primary_candidate?: boolean | null;
  confidence?: string | null;
};

export type LoadDocumentParseStop = {
  stop_type: string;
  sequence: number;
  facility_name?: string | null;
  street?: string | null;
  city?: string | null;
  state_or_province?: string | null;
  postal_code?: string | null;
  country?: string | null;
  reference_number?: string | null;
  appointment_type?: string | null;
  appointment_date?: string | null;
  appointment_time_text?: string | null;
  notes?: string | null;
};

export type LoadDocumentParseExtracted = {
  broker_name_snapshot?: string | null;
  broker_contact_name_snapshot?: string | null;
  broker_contact_phone_snapshot?: string | null;
  broker_contact_extension_snapshot?: string | null;
  broker_contact_email_snapshot?: string | null;
  broker_load_reference?: string | null;
  /** Digits as extracted from PDF — resolve tenant broker via /brokers/resolve-identity */
  broker_mc_number_snapshot?: string | null;
  broker_dot_number_snapshot?: string | null;
  mode?: string | null;
  equipment_type?: string | null;
  trailer_type?: string | null;
  trailer_size?: string | null;
  commodity?: string | null;
  estimated_weight?: number | null;
  temperature_requirement?: string | null;
  rate?: number | null;
  currency?: "CAD" | "USD" | null;
  customer_rate?: number | null;
  miles?: number | null;
  customs_broker_name?: string | null;
  references: LoadDocumentParseReference[];
  stops: LoadDocumentParseStop[];
};

export type LoadDocumentParseResponse = {
  document: { filename: string };
  extracted: LoadDocumentParseExtracted;
  raw_text: string;
  warnings: string[];
  field_confidence: Record<string, string>;
  context?: Record<string, unknown>;
};

/** Multipart PDF upload — hydrates workspace fields only; does not create a load. */
export async function parseLoadWorkspaceDocument(
  file: File,
  opts?: { emailThreadId?: number | null; loadId?: number | null; continueAnyway?: boolean },
) {
  const fd = new FormData();
  fd.append("file", file);
  if (opts?.continueAnyway) fd.append("continue_anyway", "true");
  if (opts?.emailThreadId != null && Number.isFinite(opts.emailThreadId)) {
    fd.append("email_thread_id", String(opts.emailThreadId));
  }
  if (opts?.loadId != null && Number.isFinite(opts.loadId)) {
    fd.append("load_id", String(opts.loadId));
  }
  const res = await fetchWithTenant(`${API_BASE}/loads/parse-document`, {
    method: "POST",
    body: fd,
  });
  return handle<LoadDocumentParseResponse>(res);
}

export type DuplicateLoadCandidate = {
  match_type: "exact_pdf_sha256";
  load_id: number;
  load_number: string;
  broker_name: string | null;
  broker_load_reference: string | null;
  load_status: string;
  pickup: string | null;
  delivery: string | null;
  trip_id: number | null;
  trip_status: string | null;
  person_id: number | null;
  truck_id: number | null;
  trailer_id: number | null;
};

/** A blocked duplicate review is NOT a completed parse; never hydrate from it. */
export function duplicateLoadCandidatesFromParse(
  parse: LoadDocumentParseResponse,
): DuplicateLoadCandidate[] | null {
  if (parse.context?.semantic_outcome !== "blocked_duplicate_review") return null;
  const candidates = parse.context.duplicate_candidates;
  return Array.isArray(candidates) ? candidates as DuplicateLoadCandidate[] : [];
}

export function softRateConfirmationDuplicateFromParse(
  parse: LoadDocumentParseResponse,
): DuplicateLoadCandidate[] | null {
  if (!parse.context?.rate_confirmation_duplicate_warning) return null;
  const candidates = parse.context.duplicate_candidates;
  return Array.isArray(candidates) ? candidates as DuplicateLoadCandidate[] : [];
}

export function parseApiDetailCode(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const detail = (error as { detail?: unknown }).detail;
  if (detail && typeof detail === "object" && detail !== null && "code" in detail) {
    const code = (detail as { code?: unknown }).code;
    return typeof code === "string" ? code : null;
  }
  return null;
}

export type LoadWorkspaceDraftParseResult = {
  draft: LoadWorkspaceDraft;
  parse: LoadDocumentParseResponse;
};

/** Parse + persist rate-confirmation PDF on a workspace draft (does not create a Load). */
export async function parseLoadWorkspaceDraftDocument(
  draftId: string,
  file: File,
  opts?: { expectedConcurrencyVersion?: number; continueAnyway?: boolean },
) {
  const fd = new FormData();
  fd.append("file", file);
  if (opts?.continueAnyway) fd.append("continue_anyway", "true");
  if (opts?.expectedConcurrencyVersion != null) {
    fd.append("expected_concurrency_version", String(opts.expectedConcurrencyVersion));
  }
  const res = await fetchWithTenant(
    `${API_BASE}/load-workspace-drafts/${encodeURIComponent(draftId)}/parse-document`,
    { method: "POST", body: fd },
  );
  return handle<LoadWorkspaceDraftParseResult>(res);
}

/** Object URL for the saved draft PDF (caller must revoke when done). */
export async function fetchLoadWorkspaceDraftRateConfirmationPdfObjectUrl(
  draftId: string,
): Promise<string | null> {
  const res = await fetchWithTenant(
    `${API_BASE}/load-workspace-drafts/${encodeURIComponent(draftId)}/rate-confirmation-pdf`,
  );
  if (res.status === 404) return null;
  if (!res.ok) {
    await handle(res);
    return null;
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

/** Object URL for the promoted load's stored rate confirmation PDF (caller must revoke when done). */
export async function fetchLoadRateConfirmationPdfObjectUrl(
  loadId: number,
): Promise<{ url: string | null; revisedCount: number }> {
  const res = await fetchWithTenant(
    `${API_BASE}/loads/${encodeURIComponent(String(loadId))}/rate-confirmation-pdf`,
  );
  if (res.status === 404) return { url: null, revisedCount: 0 };
  if (!res.ok) {
    await handle(res);
    return { url: null, revisedCount: 0 };
  }
  const revisedCount = Number(res.headers.get("X-Revised-Rate-Confirmations") || "0");
  const blob = await res.blob();
  return {
    url: URL.createObjectURL(blob),
    revisedCount: Number.isFinite(revisedCount) && revisedCount > 0 ? revisedCount : 0,
  };
}

export type BrokerResolveIdentity = {
  broker_id: number | null;
  matched_by: "mc" | "dot" | null;
  broker: Broker | null;
};

export async function resolveBrokerIdentity(params: { mc_number?: string; dot_number?: string }) {
  const url = new URL(`${API_BASE}/brokers/resolve-identity`, window.location.origin);
  if (params.mc_number?.trim()) url.searchParams.set("mc_number", params.mc_number.trim());
  if (params.dot_number?.trim()) url.searchParams.set("dot_number", params.dot_number.trim());
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<BrokerResolveIdentity>(res);
}

export type LoadUpdatePayload = LoadWritePayload & { expected_concurrency_version: number };

export async function updateLoad(id: number, payload: LoadUpdatePayload) {
  const res = await fetchWithTenant(`${API_BASE}/loads/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Load>(res);
}

export type LoadReparseChange = {
  field: string;
  label: string;
  current_value?: unknown;
  revised_value?: unknown;
  editable?: boolean;
  explanation?: string;
};

export type LoadReparseProposal = {
  changes: LoadReparseChange[];
  revised_parse: LoadDocumentParseResponse;
  integrity: string;
  verdict: "strong" | "needs_confirmation" | "blocked" | string;
  summary: string;
  reasons?: string[];
  acknowledgement_required?: boolean;
  expires_at: number;
};

/** Attach a revised rate confirmation PDF without changing load business fields (Milestone B1). */
export type LoadRevisedAttachmentResult = {
  load_id: number;
  pdf_reuse_status: string;
  stored_new: boolean;
  revised_count: number;
  revision_index: number | null;
  sha256: string;
  filename: string;
  storage_key: string | null;
  uploaded_at: string | null;
  storage_backend: string;
  message: string;
};

export async function attachRevisedRateConfirmation(loadId: number, file: File) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetchWithTenant(
    `${API_BASE}/loads/${loadId}/rate-confirmation-revised-attachment`,
    { method: "POST", body: fd },
  );
  return handle<LoadRevisedAttachmentResult>(res);
}

/** Suggest differences for a revised PDF. Does not change the load. */
export async function reparseLoadRateConfirmation(loadId: number, file: File) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/loads/${loadId}/rate-confirmation-reparse`, {
    method: "POST",
    body: fd,
  });
  return handle<LoadReparseProposal>(res);
}

/** Save the form, replace the verified JSON, and store the revised PDF beside the original. */
export async function saveLoadReparse(
  loadId: number,
  file: File,
  revisedParse: LoadDocumentParseResponse,
  payload: LoadUpdatePayload,
  integrity: string,
  expiresAt: number,
  acknowledgementRequired: boolean,
  acknowledgementReason: string,
) {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("payload", JSON.stringify(payload));
  fd.append("revised_parse", JSON.stringify(revisedParse));
  fd.append("integrity", integrity);
  fd.append("expires_at", String(expiresAt));
  fd.append("acknowledgement_required", acknowledgementRequired ? "true" : "false");
  fd.append("acknowledgement_reason", acknowledgementReason);
  const res = await fetchWithTenant(`${API_BASE}/loads/${loadId}/rate-confirmation-reparse/save`, {
    method: "POST",
    body: fd,
  });
  return handle<Load>(res);
}

/** POST /loads/{id}/mark-ready — draft → ready; requires expected_concurrency_version from last read/save. */
export async function markLoadReady(loadId: number, expectedConcurrencyVersion: number) {
  const res = await fetchWithTenant(`${API_BASE}/loads/${loadId}/mark-ready`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_concurrency_version: expectedConcurrencyVersion }),
  });
  return handle<Load>(res);
}

export async function cancelLoad(
  loadId: number,
  expectedConcurrencyVersion: number,
  reason: string,
): Promise<Load> {
  const res = await fetchWithTenant(`${API_BASE}/loads/${loadId}/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      expected_concurrency_version: expectedConcurrencyVersion,
      reason,
    }),
  });
  return handle<Load>(res);
}

export type CustomsBroker = {
  id: number;
  tenant_id?: number;
  legal_name: string;
  phone_primary?: string | null;
  is_active?: boolean;
  fax?: string | null;
};

export async function listCustomsBrokers(params: {
  page?: number;
  size?: number;
  include_inactive?: boolean;
} = {}) {
  const url = new URL(`${API_BASE}/customs-brokers`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.include_inactive) url.searchParams.set("include_inactive", "true");
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<CustomsBroker>>(res);
}

export async function confirmLoadDocumentSnapshot(loadId: number, expectedConcurrencyVersion: number) {
  const res = await fetchWithTenant(`${API_BASE}/loads/${loadId}/confirm-document-snapshot`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_concurrency_version: expectedConcurrencyVersion }),
  });
  return handle<Load>(res);
}

export type DispatchBoard = Record<string, Load[]>;

export async function getDispatchBoard(search?: string) {
  const url = new URL(`${API_BASE}/dispatch/board`, window.location.origin);
  if (search) url.searchParams.set("search", search);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<DispatchBoard>(res);
}

export type LoadNote = {
  id: number;
  body: string;
  author_user_id?: string | null;
  created_at: string;
};

export async function getLoadNotes(loadId: number) {
  const base = (API_BASE || "/api/v1").replace(/\/+$/, "");
  const url = new URL(`${base}/loads/${loadId}/notes`, window.location.origin);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<LoadNote[]>(res);
}

export async function addLoadNote(loadId: number, body: string) {
  const base = (API_BASE || "/api/v1").replace(/\/+$/, "");
  const url = new URL(`${base}/loads/${loadId}/notes`, window.location.origin);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ body }),
  });
  return handle<LoadNote>(res);
}

export type LoadPodEvidence = {
  id: number;
  load_id: number;
  file_sha256: string;
  original_filename?: string | null;
  content_type?: string | null;
  file_size_bytes: number;
  uploaded_at: string;
  actor_user_id?: number | null;
  actor_label?: string | null;
};

export async function listLoadPodEvidence(loadId: number): Promise<LoadPodEvidence[]> {
  const base = (API_BASE || "/api/v1").replace(/\/+$/, "");
  const url = new URL(`${base}/loads/${loadId}/pod`, window.location.origin);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  const data = await handle<{ items: LoadPodEvidence[] }>(res);
  return data.items;
}

export async function uploadLoadPodEvidence(loadId: number, file: File): Promise<LoadPodEvidence> {
  const base = (API_BASE || "/api/v1").replace(/\/+$/, "");
  const url = new URL(`${base}/loads/${loadId}/pod`, window.location.origin);
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
    body: form,
  });
  return handle<LoadPodEvidence>(res);
}

export async function downloadLoadPodEvidenceFile(
  loadId: number,
  podId: number,
  filename?: string | null
): Promise<void> {
  const base = (API_BASE || "/api/v1").replace(/\/+$/, "");
  const url = new URL(`${base}/loads/${loadId}/pod/${podId}/file`, window.location.origin);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  if (!res.ok) {
    await handle(res);
    return;
  }
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename?.trim() || `pod-${podId}`;
  anchor.click();
  URL.revokeObjectURL(objectUrl);
}

export async function listBrokers(
  params: {
    page?: number;
    size?: number;
    q?: string;
    include_archived?: boolean;
    sort?: "name_asc" | "name_desc" | "id_desc";
  } = {}
) {
  const url = new URL(`${API_BASE}/brokers`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.q?.trim()) url.searchParams.set("q", params.q.trim());
  if (params.include_archived) url.searchParams.set("include_archived", "true");
  if (params.sort) url.searchParams.set("sort", params.sort);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<Broker>>(res);
}

export async function createBroker(payload: Partial<Broker> & { name?: string; display_name?: string; legal_name?: string }) {
  const res = await fetchWithTenant(`${API_BASE}/brokers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Broker>(res);
}

export async function getBroker(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${id}`);
  return handle<Broker>(res);
}

export async function updateBroker(id: number, payload: Partial<Broker>) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Broker>(res);
}

export type BrokerWorkspace = {
  broker: Broker;
  contacts: BrokerContact[];
  domains: BrokerDomain[];
  aliases: BrokerAlias[];
  known_senders: BrokerKnownSender[];
};

export async function getBrokerWorkspace(brokerId: number, params: { include_archived?: boolean } = {}) {
  const url = new URL(`${API_BASE}/brokers/${brokerId}/workspace`, window.location.origin);
  if (params.include_archived === false) url.searchParams.set("include_archived", "false");
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<BrokerWorkspace>(res);
}

export async function archiveBroker(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${id}/archive`, { method: "POST" });
  return handle<Broker>(res);
}

export async function unarchiveBroker(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${id}/unarchive`, { method: "POST" });
  return handle<Broker>(res);
}

export type BrokerContact = {
  id: number;
  broker_id: number;
  name: string;
  first_name?: string | null;
  last_name?: string | null;
  role?: string | null;
  department?: string | null;
  phone?: string | null;
  extension?: string | null;
  fax?: string | null;
  email?: string | null;
  is_primary: boolean;
  notes?: string | null;
  is_active: boolean;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
};

export type BrokerDomain = {
  id: number;
  tenant_id: number;
  broker_id: number;
  domain: string;
  is_primary: boolean;
  notes?: string | null;
  is_active: boolean;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
};

export type BrokerAlias = {
  id: number;
  tenant_id: number;
  broker_id: number;
  alias: string;
  alias_type: string;
  is_active: boolean;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
};

export type BrokerKnownSender = {
  id: number;
  tenant_id: number;
  broker_id: number;
  email_normalized: string;
  notes?: string | null;
  is_active: boolean;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
};

export async function listBrokerContacts(brokerId: number, params: { page?: number; size?: number; include_archived?: boolean } = {}) {
  const url = new URL(`${API_BASE}/brokers/${brokerId}/contacts`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.include_archived) url.searchParams.set("include_archived", "true");
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<BrokerContact>>(res);
}

export async function createBrokerContact(
  brokerId: number,
  payload: {
    name: string;
    first_name?: string | null;
    last_name?: string | null;
    role?: string | null;
    department?: string | null;
    phone?: string | null;
    extension?: string | null;
    fax?: string | null;
    email?: string | null;
    is_primary?: boolean;
    notes?: string | null;
  }
) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${brokerId}/contacts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<BrokerContact>(res);
}

export async function listBrokerDomains(brokerId: number, params: { page?: number; size?: number; include_archived?: boolean } = {}) {
  const url = new URL(`${API_BASE}/brokers/${brokerId}/domains`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.include_archived) url.searchParams.set("include_archived", "true");
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<BrokerDomain>>(res);
}

export async function createBrokerDomain(
  brokerId: number,
  payload: { domain: string; is_primary?: boolean; notes?: string | null }
) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${brokerId}/domains`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<BrokerDomain>(res);
}

export async function listBrokerAliases(brokerId: number, params: { page?: number; size?: number; include_archived?: boolean } = {}) {
  const url = new URL(`${API_BASE}/brokers/${brokerId}/aliases`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.include_archived) url.searchParams.set("include_archived", "true");
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<BrokerAlias>>(res);
}

export async function createBrokerAlias(
  brokerId: number,
  payload: { alias: string; alias_type?: string }
) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${brokerId}/aliases`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<BrokerAlias>(res);
}

export async function createBrokerKnownSender(
  brokerId: number,
  payload: { email: string; notes?: string | null }
) {
  const res = await fetchWithTenant(`${API_BASE}/brokers/${brokerId}/known-senders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<BrokerKnownSender>(res);
}

export type Truck = {
  id: number;
  unit_number: string;
  vin: string;
  year?: number | null;
  make?: string | null;
  model?: string | null;
  plate_number?: string | null;
  status?: string;
  registered_owner_name?: string | null;
  plate_owner_name?: string | null;
  lessor_name?: string | null;
  lessor_address?: string | null;
  lessor_phone?: string | null;
  lessor_email?: string | null;
  lessor_fax?: string | null;
  asset_type?: string | null;
  ownership_type?: string;
  created_at?: string;
  updated_at?: string;
  [key: string]: unknown;
};
export async function listTrucks(params: { page?: number; size?: number; status?: string[]; q?: string } = {}) {
  const url = new URL(`${API_BASE}/trucks`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.q?.trim()) url.searchParams.set("q", params.q.trim());
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.status) params.status.forEach((s) => url.searchParams.append("status", s));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<Truck>>(res);
}

/** Autocomplete list for the truck asset type: starters plus values already saved for this company. */
export async function listTruckAssetTypeSuggestions() {
  const res = await fetchWithTenant(`${API_BASE}/trucks/asset-type-suggestions`);
  return handle<string[]>(res);
}

export type FleetOwnerCandidate = { person_id: number; first_name: string; last_name: string };
/** Active drivers who may be picked as owner of an owner-operator truck or trailer. */
export async function listFleetOwnerCandidates() {
  const res = await fetchWithTenant(`${API_BASE}/trucks/owner-candidates`);
  return handle<FleetOwnerCandidate[]>(res);
}

export type VinLookupResult = {
  status: "ok" | "not_decoded" | "unavailable";
  vin: string;
  error: string | null;
  suggestions: Record<"year" | "make" | "model" | "engine_make" | "engine_model" | "horsepower" | "fuel_type", string | number | null>;
  info: { body_class: string | null; weight_class: string | null };
};
/** NHTSA VIN decode through our API; suggestions only. */
export async function lookupVin(vin: string) {
  const res = await fetchWithTenant(`${API_BASE}/trucks/vin-lookup/${encodeURIComponent(vin)}`);
  return handle<VinLookupResult>(res);
}

export type RegistrationKind = "trucks" | "trailers";
export type RegistrationReadResult = {
  status: "ok" | "not_available" | "unavailable";
  message?: string;
  suggestions: Record<string, string>;
  warnings: { field: string; message: string }[];
  not_read_clearly: string[];
  /** Form fields filled from a medium-confidence read: the form marks them "Please check". */
  check_fields?: string[];
};
/** Send a registration to the Claude reader; returns form suggestions only, nothing is saved. */
export async function readRegistration(kind: RegistrationKind, file: File) {
  const body = new FormData();
  body.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/${kind}/registration-read`, { method: "POST", body });
  return handle<RegistrationReadResult>(res);
}
export type SavedRegistrationDocument = { id: number; filename: string; created_at?: string };
/** Keep the original registration on the saved truck/trailer (called after save). */
export async function uploadRegistrationDocument(kind: RegistrationKind, id: number, file: File) {
  const body = new FormData();
  body.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/registration-document`, { method: "POST", body });
  return handle<{ id: number }>(res);
}

export async function getTruck(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${id}`);
  return handle<Truck>(res);
}

export type TruckCreatePayload = {
  unit_number: string;
  vin: string;
  year?: number | null;
  make?: string | null;
  model?: string | null;
  color?: string | null;
  plate_number?: string | null;
  plate_region?: string | null;
  ownership_type?: string;
  owner_person_id?: number | null;
  registered_owner_name?: string | null;
  plate_owner_name?: string | null;
  lessor_name?: string | null;
  lessor_address?: string | null;
  lessor_phone?: string | null;
  lessor_email?: string | null;
  lessor_fax?: string | null;
  asset_type?: string | null;
  purchase_date?: string | null;
  purchase_price?: number | null;
  engine_make?: string | null;
  engine_model?: string | null;
  engine_serial?: string | null;
  horsepower?: number | null;
  fuel_type?: string | null;
  transmission?: string | null;
  num_axles?: number | null;
  gvwr_lbs?: number | null;
  odometer_at_purchase?: number | null;
  current_odometer?: number | null;
  odometer_last_updated?: string | null;
  insurance_carrier?: string | null;
  insurance_policy_number?: string | null;
  insurance_expiry?: string | null;
  status?: string;
  notes?: string | null;
  [key: string]: unknown;
};
export async function createTruck(payload: TruckCreatePayload) {
  const res = await fetchWithTenant(`${API_BASE}/trucks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Truck>(res);
}

export type TruckUpdatePayload = Partial<TruckCreatePayload>;
export async function updateTruck(id: number, payload: TruckUpdatePayload) {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Truck>(res);
}

export type Trailer = {
  id: number;
  unit_number: string;
  vin?: string | null;
  year?: number | null;
  make?: string | null;
  model?: string | null;
  trailer_type?: string | null;
  plate_number?: string | null;
  status?: string;
  ownership_type?: string;
  length_ft?: number | null;
  created_at?: string;
  updated_at?: string;
  [key: string]: unknown;
};
export async function listTrailers(params: { page?: number; size?: number; status?: string[]; q?: string } = {}) {
  const url = new URL(`${API_BASE}/trailers`, window.location.origin);
  if (params.page) url.searchParams.set("page", String(params.page));
  if (params.q?.trim()) url.searchParams.set("q", params.q.trim());
  if (params.size) url.searchParams.set("size", String(params.size));
  if (params.status) params.status.forEach((s) => url.searchParams.append("status", s));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PagedResponse<Trailer>>(res);
}

export async function getTrailer(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/trailers/${id}`);
  return handle<Trailer>(res);
}

export type TrailerCreatePayload = {
  unit_number: string;
  vin?: string | null;
  year?: number | null;
  make?: string | null;
  model?: string | null;
  plate_number?: string | null;
  plate_region?: string | null;
  trailer_type?: string;
  length_ft?: number | null;
  num_axles?: number | null;
  gvwr_lbs?: number | null;
  door_type?: string | null;
  reefer_make?: string | null;
  reefer_model?: string | null;
  reefer_serial?: string | null;
  ownership_type?: string;
  owner_person_id?: number | null;
  registered_owner_name?: string | null;
  plate_owner_name?: string | null;
  lessor_name?: string | null;
  lessor_address?: string | null;
  lessor_phone?: string | null;
  lessor_email?: string | null;
  lessor_fax?: string | null;
  purchase_date?: string | null;
  purchase_price?: number | null;
  insurance_carrier?: string | null;
  insurance_policy_number?: string | null;
  insurance_expiry?: string | null;
  status?: string;
  notes?: string | null;
  [key: string]: unknown;
};
export async function createTrailer(payload: TrailerCreatePayload) {
  const res = await fetchWithTenant(`${API_BASE}/trailers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Trailer>(res);
}

export type TrailerUpdatePayload = Partial<TrailerCreatePayload>;
export async function updateTrailer(id: number, payload: TrailerUpdatePayload) {
  const res = await fetchWithTenant(`${API_BASE}/trailers/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<Trailer>(res);
}

export async function listDrivers(
  params: { limit?: number; offset?: number; include_inactive?: boolean; q?: string } = {},
) {
  const sp = new URLSearchParams();
  if (params.limit != null) sp.set("limit", String(params.limit));
  if (params.offset != null) sp.set("offset", String(params.offset));
  if (params.include_inactive != null) sp.set("include_inactive", String(params.include_inactive));
  if (params.q != null && params.q.trim() !== "") sp.set("q", params.q.trim());
  const qs = sp.toString();
  const url = `${API_BASE}/people-roster${qs ? `?${qs}` : ""}`;
  const res = await fetchWithTenant(url);
  return handle<Driver[]>(res);
}

export type EquipmentAssignmentHints = {
  person_id?: number | null;
  truck_id: number | null;
  trailer_id: number | null;
  truck_source?: string | null;
  trailer_source?: string | null;
  driver_source?: string | null;
  warnings?: string[];
};

/** EQ02 confirmed physical equipment, independent of Trip planned assignment. */
export type CurrentEquipmentState = {
  truck_id: number;
  person_id: number | null;
  trailer_id: number | null;
  version: number;
};

export async function getCurrentEquipmentState(truckId: number): Promise<CurrentEquipmentState> {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${truckId}/equipment-state`);
  return handle<CurrentEquipmentState>(res);
}

export async function confirmCurrentEquipment(
  truckId: number,
  body: { person_id: number; trailer_id: number; expected_version: number },
): Promise<CurrentEquipmentState> {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${truckId}/confirm-current`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<CurrentEquipmentState>(res);
}

export async function changeCurrentEquipment(
  truckId: number,
  body: {
    operation: "confirm_driver" | "release_driver" | "hook_trailer" | "drop_trailer";
    expected_version: number;
    person_id?: number | null;
    trailer_id?: number | null;
  },
): Promise<CurrentEquipmentState> {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${truckId}/equipment-state`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<CurrentEquipmentState>(res);
}

export type DriverAssignmentHints = EquipmentAssignmentHints;

export async function getDriverAssignmentHints(personId: number) {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/assignment-hints`);
  return handle<DriverAssignmentHints>(res);
}

export async function getTruckAssignmentHints(truckId: number) {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${truckId}/assignment-hints`);
  return handle<EquipmentAssignmentHints>(res);
}

/** Create planned trip for a load and persist movement assignment on the Trip (not Load). */
export async function createTripForLoadAssignment(
  loadId: number,
  assignment: TripAssignmentPayload,
): Promise<TripDetail> {
  const trip = await createPlannedTrip({
    load_ids: [loadId],
    person_id: assignment.person_id,
    truck_id: assignment.truck_id,
    trailer_id: assignment.trailer_id,
  });
  try {
    return await updateTripAssignment(trip.id, assignment);
  } catch (e) {
    throw new TripAssignmentPartialError(trip.id, trip.trip_number, e);
  }
}

export async function getTruckSuggestedTrailer(truckId: number) {
  const res = await fetchWithTenant(`${API_BASE}/trucks/${truckId}/suggested-trailer`);
  return handle<{ trailer_id: number | null }>(res);
}

/** Applicant (invite-link token) flow: no session required. */
export type PersonApplicationRejectRequest = {
  rejection_reason: string;
};

export type PersonApplicationListItem = {
  id: number;
  tenant_id: number;
  status: string;
  /** pending | pending_downstream | complete */
  setup_status?: string;
  application_type?: string;
  requested_role_code?: string;
  first_name?: string | null;
  last_name?: string | null;
  email?: string | null;
  phone?: string | null;
  submitted_at?: string | null;
  source?: string | null;
  created_at: string;
  /** submitted | processing | hr_payroll | complete | rejected — admin queue routing (API excludes complete). */
  current_workflow_lane?: string;
  /** Set when admin opens detail / starts review (SUBMITTED only until approve/reject). */
  reviewed_at?: string | null;
  rehire_person_id?: number | null;
};

/** Resolved APPLICATION_ROLE_FIELDS config (backend: app/constants/application_role_fields.py): the one source for how
 * the applicant application and the review page differ per application role. */
export type ApplicationRoleConfig = {
  application_type: string;
  driving: boolean;
  labels: Record<string, string>;
  hidden: string[];
  extra_sections: {
    key: string;
    title: string;
    fields: { key: string; label: string; type: "select" | "text"; options?: string[]; placeholder?: string }[];
  }[];
  documents: { key: string; label: string; desc: string; required: boolean; icon?: string }[];
  required: { tax_id?: boolean; licence_class?: boolean };
  licence_countries: string[];
  address_countries: string[];
  no_licence_option: boolean;
  photo_id_types: { value: string; label: string }[];
  forced: Record<string, string>;
  submit_required: string[];
};

export type ApplicantApplication = {
  id: number;
  tenant_id: number;
  person_id?: number | null;
  status: string;
  source?: string | null;
  application_type?: string;
  role_config?: ApplicationRoleConfig | null;
  requested_role_code?: string;
  reviewed_at?: string | null;
  reviewed_by_user_id?: number | null;
  approved_at?: string | null;
  approved_by_user_id?: number | null;
  onboarded_at?: string | null;
  onboarded_by_user_id?: number | null;
  /** pending | pending_downstream | complete */
  setup_status?: string;
  /** submitted | processing | hr_payroll | complete | rejected */
  current_workflow_lane?: string;
  rejection_reason?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  phone?: string | null;
  email?: string | null;
  address_street?: string | null;
  address_city?: string | null;
  address_region?: string | null;
  address_postal?: string | null;
  zip_code?: string | null;
  address_country?: string | null;
  driver_license_number?: string | null;
  license_region?: string | null;
  license_expiry?: string | null;
  submitted_at?: string | null;
  created_at: string;
  updated_at: string;
  tax_id_last4?: string | null;
  tax_id_type?: string | null;
  tax_id_country?: string | null;
  tax_id_on_file?: boolean;
  intake_payload?: Record<string, unknown> | null;
  /** Admin GET: frozen intake JSON at applicant submit (evidence). */
  intake_submitted_snapshot?: Record<string, unknown> | null;
  /** Admin GET: audit entries for review-field edits. */
  intake_review_audit?: Array<{ at?: string; by_user_id?: number; changed_keys?: string[] }> | null;
  /** When true, applicant may upload step-4 documents after submit (document-resume token). */
  document_resume_active?: boolean;
  rehire_person_id?: number | null;
  reopened_from_rejection_at?: string | null;
};

/** Used by OnboardingApplicantPage (same shape as ApplicantApplication). */
export type PersonApplication = ApplicantApplication;

/** Admin PATCH body for correcting structured applicant fields (review workspace). */
export type PersonApplicationReviewPatchPayload = {
  first_name?: string | null;
  last_name?: string | null;
  phone?: string | null;
  email?: string | null;
  address_street?: string | null;
  address_city?: string | null;
  address_region?: string | null;
  address_postal?: string | null;
  zip_code?: string | null;
  address_country?: string | null;
  driver_license_number?: string | null;
  license_region?: string | null;
  /** Stored in intake_payload.license_issuing_country (US/CA); independent of address_country. */
  license_issuing_country?: string | null;
  license_expiry?: string | null;
  middle_name?: string | null;
  date_of_birth?: string | null;
  license_issue_date?: string | null;
  cdl_class?: string | null;
  endorsements?: string | null;
  restrictions?: string | null;
  conditions?: string | null;
};

export type ApplicantApplicationUpdatePayload = {
  first_name?: string;
  last_name?: string;
  phone?: string;
  email?: string;
  address_street?: string;
  address_city?: string;
  address_region?: string;
  address_postal?: string;
  zip_code?: string;
  address_country?: string;
  driver_license_number?: string;
  license_region?: string;
  license_expiry?: string;
  submit?: boolean;
};

export async function getApplicantApplication(token: string): Promise<ApplicantApplication> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application`, window.location.origin);
  url.searchParams.set("token", token);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<ApplicantApplication>(res);
}

export async function listPersonApplicationsForAdmin(params: {
  status?: string;
  /** hr_payroll + SUBMITTED = People -> New hire (screened, waiting for HR). */
  lane?: string;
  /** Include finished applications (Onboarding history). */
  include_complete?: boolean;
  limit?: number;
  offset?: number;
} = {}): Promise<PersonApplicationListItem[]> {
  const url = new URL(`${API_BASE}/application-onboarding/applications`, window.location.origin);
  if (params.status) url.searchParams.set("status", params.status);
  if (params.lane) url.searchParams.set("lane", params.lane);
  if (params.include_complete) url.searchParams.set("include_complete", "true");
  if (params.limit) url.searchParams.set("limit", String(params.limit));
  if (params.offset) url.searchParams.set("offset", String(params.offset));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PersonApplicationListItem[]>(res);
}

export async function getPersonApplicationForAdmin(id: number): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}`);
  return handle<ApplicantApplication>(res);
}

/** Idempotent: while SUBMITTED, sets reviewed_at so the admin queue moves the row to Processing. */
export async function markAdminReviewEngaged(applicationId: number): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${applicationId}/mark-admin-review-engaged`,
    { method: "POST" },
  );
  return handle<ApplicantApplication>(res);
}

// ---- People workspace (maintained `people` master; tenant admin + admin_sensitive) ----

export type PersonRoleSummary = {
  id: number;
  role_code: string;
  is_primary: boolean;
  is_active: boolean;
  created_at: string;
  updated_at?: string | null;
};

export type PersonWorkDetailsSummary = {
  employment_relationship_type: string;
  driver_operating_subtype: string;
  is_team_driver: boolean;
  provides_own_truck: boolean;
  provides_own_trailer: boolean;
  equipment_contribution_type: string;
  insurance_commercial_approved: boolean;
};

export type OperationalDriverSummary = {
  driver_id: number;
  is_active: boolean;
  first_name: string;
  last_name: string;
  payee_id?: number | null;
};

export type CompensationSummary = {
  payee_id?: number | null;
  worker_type?: string | null;
  gross_calc_type?: string | null;
  hourly_rate?: string | null;
  cpm_loaded?: string | null;
  cpm_empty?: string | null;
  percent_rate?: string | null;
  salary_amount?: string | null;
  flat_amount?: string | null;
  settlement_frequency?: string | null;
  participates_in_fuel_discount_program?: boolean | null;
  dispatch_fee_enabled?: boolean | null;
  dispatch_fee_rate?: string | null;
  dispatch_fee_basis?: string | null;
};

export type LinkedPersonApplicationSummary = {
  id: number;
  status: string;
  setup_status?: string | null;
  /** Raw `person_applications.current_workflow_lane`. */
  current_workflow_lane?: string | null;
};

export type PeopleStatus = "ACTIVE" | "SUSPENDED" | "DISABLED";

export type PeopleListItem = {
  id: number;
  tenant_id: number;
  user_id: string;
  employee_number?: number | null;
  employee_id?: string | null;
  /** employee / driver_inc / owner_operator */
  employment_relationship_type?: string | null;
  first_name: string;
  last_name: string;
  phone?: string | null;
  email?: string | null;
  city?: string | null;
  region?: string | null;
  status: PeopleStatus;
  created_at: string;
  updated_at: string;
  /** Active `person_roles` only; read-only list hint. */
  active_role_codes: string[];
  primary_role_code?: string | null;
  is_owner?: boolean;
  /** Latest linked onboarding application (same ordering as detail). */
  latest_application?: LinkedPersonApplicationSummary | null;
};

export type PersonCredentialOut = {
  id: number;
  tenant_id: number;
  person_id: number;
  credential_type: string;
  number?: string | null;
  class?: string | null;
  region?: string | null;
  country?: string | null;
  endorsements?: string | null;
  restrictions?: string | null;
  conditions?: string | null;
  issue_date?: string | null;
  expiry_date?: string | null;
  is_current: boolean;
  verified_by_user_id?: number | null;
  verified_at?: string | null;
  evidence_document_id?: number | null;
  verification_state?: "verified" | "unverified" | "invalidated" | "expired" | null;
  created_at: string;
  updated_at: string;
};

export type PeopleDetail = PeopleListItem & {
  middle_name?: string | null;
  date_of_birth?: string | null;
  sex?: string | null;
  height?: string | null;
  mobile_phone?: string | null;
  home_phone?: string | null;
  work_phone?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_relationship?: string | null;
  emergency_contact_phone?: string | null;
  nationality?: string | null;
  tax_id_last4?: string | null;
  tax_id_type?: string | null;
  tax_id_country?: string | null;
  driver_license_number?: string | null;
  license_region?: string | null;
  license_issuing_country?: string | null;
  license_issue_date?: string | null;
  license_expiry?: string | null;
  cdl_class?: string | null;
  endorsements?: string | null;
  restrictions?: string | null;
  conditions?: string | null;
  dot_medical_card_expiry?: string | null;
  years_experience?: string | null;
  total_miles?: string | null;
  equipment_types?: string | null;
  accidents_last_3_years?: string | null;
  violations_last_3_years?: string | null;
  employment_relationship_type?: string | null;
  driver_operating_subtype?: string | null;
  is_team_driver?: boolean | null;
  team_role_type?: string | null;
  provides_own_truck?: boolean | null;
  provides_own_trailer?: boolean | null;
  equipment_contribution_type?: string | null;
  insurance_commercial_approved?: boolean | null;
  hire_date?: string | null;
  termination_date?: string | null;
  agree_info_accurate?: boolean | null;
  agree_background_check?: boolean | null;
  agree_dot_compliance?: boolean | null;
  application_compliance_acknowledged_at?: string | null;
  employment_history?: unknown[] | null;
  personal_references?: unknown[] | null;
  street_address?: string | null;
  postal_code?: string | null;
  zip_code?: string | null;
  country?: string | null;
  notes?: string | null;
  platform_user_id?: string | null;
  /** the person's workspace login in the company database (null/absent = no sign-in) */
  tenant_user_id?: number | null;
  roles: PersonRoleSummary[];
  person_work_details?: PersonWorkDetailsSummary | null;
  operational_drivers: OperationalDriverSummary[];
  compensation: CompensationSummary;
  credentials?: PersonCredentialOut[];
};

export type PeopleCorePatchPayload = {
  first_name?: string;
  last_name?: string;
  middle_name?: string | null;
  date_of_birth?: string | null;
  sex?: string | null;
  height?: string | null;
  phone?: string | null;
  mobile_phone?: string | null;
  home_phone?: string | null;
  work_phone?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_relationship?: string | null;
  emergency_contact_phone?: string | null;
  nationality?: string | null;
  tax_id_last4?: string | null;
  tax_id_type?: string | null;
  tax_id_country?: string | null;
  driver_license_number?: string | null;
  license_region?: string | null;
  license_issuing_country?: string | null;
  license_issue_date?: string | null;
  license_expiry?: string | null;
  cdl_class?: string | null;
  endorsements?: string | null;
  restrictions?: string | null;
  conditions?: string | null;
  dot_medical_card_expiry?: string | null;
  years_experience?: string | null;
  total_miles?: string | null;
  equipment_types?: string | null;
  accidents_last_3_years?: string | null;
  violations_last_3_years?: string | null;
  employment_relationship_type?: string | null;
  driver_operating_subtype?: string | null;
  is_team_driver?: boolean | null;
  team_role_type?: string | null;
  provides_own_truck?: boolean | null;
  provides_own_trailer?: boolean | null;
  equipment_contribution_type?: string | null;
  insurance_commercial_approved?: boolean | null;
  hire_date?: string | null;
  termination_date?: string | null;
  agree_info_accurate?: boolean | null;
  agree_background_check?: boolean | null;
  agree_dot_compliance?: boolean | null;
  employment_history?: Record<string, string | null>[] | null;
  personal_references?: Record<string, string | null>[] | null;
  email?: string | null;
  street_address?: string | null;
  city?: string | null;
  region?: string | null;
  postal_code?: string | null;
  zip_code?: string | null;
  country?: string | null;
  notes?: string | null;
};

export type PeoplePatchResult = {
  person: PeopleDetail;
  linked_operational_driver_ids: number[];
};

/** People workspace maintenance corrections (subset of tenant_audit_logs). */
export type PeopleAuditLogEntry = {
  id: number;
  action: string;
  created_at: string;
  actor_user_id?: number | null;
  actor_email?: string | null;
  ip?: string | null;
  user_agent?: string | null;
  changed_keys: string[];
  snapshot: Record<string, unknown>;
};

export type AuditEventRow = {
  id: number;
  event_at: string;
  actor_user_id?: number | null;
  actor_label?: string | null;
  module: string;
  entity_type: string;
  entity_id: string;
  entity_label?: string | null;
  action: string;
  request_id?: string | null;
  correlation_id?: string | null;
  source: string;
  visibility: string;
  reason_note?: string | null;
  changed_fields: Record<string, { before?: unknown; after?: unknown; redacted?: boolean }>;
};

export async function listAuditEventsByEntity(
  entityType: string,
  entityId: string,
  opts?: { limit?: number; offset?: number },
): Promise<AuditEventRow[]> {
  const q = new URLSearchParams({
    entity_type: entityType,
    entity_id: entityId,
    limit: String(opts?.limit ?? 50),
    offset: String(opts?.offset ?? 0),
  });
  const res = await fetchWithTenant(`${API_BASE}/audit-events/by-entity?${q.toString()}`);
  return handle<AuditEventRow[]>(res);
}

export async function listPersonWorkspaceAuditLog(
  personId: number,
  params: { limit?: number; offset?: number } = {},
): Promise<PeopleAuditLogEntry[]> {
  const url = new URL(`${API_BASE}/people/${personId}/audit-log`, window.location.origin);
  if (params.limit != null) url.searchParams.set("limit", String(params.limit));
  if (params.offset != null) url.searchParams.set("offset", String(params.offset));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PeopleAuditLogEntry[]>(res);
}

export async function listPeopleForWorkspace(params: {
  q?: string;
  limit?: number;
  offset?: number;
  include_disabled?: boolean;
} = {}): Promise<PeopleListItem[]> {
  const url = new URL(`${API_BASE}/people`, window.location.origin);
  if (params.q?.trim()) url.searchParams.set("q", params.q.trim());
  if (params.limit != null) url.searchParams.set("limit", String(params.limit));
  if (params.offset != null) url.searchParams.set("offset", String(params.offset));
  if (params.include_disabled) url.searchParams.set("include_disabled", "true");
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle<PeopleListItem[]>(res);
}

export async function getPersonWorkspaceDetail(personId: number): Promise<PeopleDetail> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}`);
  return handle<PeopleDetail>(res);
}

export type PeopleDocumentOut = {
  id: number;
  person_id: number;
  doc_type: string;
  title: string | null;
  document_date: string | null;
  expiry_date: string | null;
  status: string;
  review_status: string;
  reviewed_at: string | null;
  is_active: boolean;
  is_current?: boolean;
  deactivated_reason?: string | null;
  created_at?: string;
};

export type PeopleDocumentFileOut = {
  id: number;
  people_document_id: number;
  storage_key: string;
  original_filename: string | null;
  content_type: string | null;
};

export async function listPeopleDocuments(personId: number, includeInactive = false): Promise<PeopleDocumentOut[]> {
  const res = await fetchWithTenant(
    `${API_BASE}/people-documents/${personId}${includeInactive ? "?include_inactive=true" : ""}`,
  );
  return handle<PeopleDocumentOut[]>(res);
}

export async function createPeopleDocument(
  personId: number,
  payload: { doc_type: string; title?: string; expiry_date?: string; is_current?: boolean },
): Promise<PeopleDocumentOut> {
  const res = await fetchWithTenant(`${API_BASE}/people-documents/${personId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PeopleDocumentOut>(res);
}

export async function uploadPeopleDocumentFile(documentId: number, file: File): Promise<PeopleDocumentFileOut> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/people-documents/${documentId}/files`, {
    method: "POST",
    body: form,
  });
  return handle<PeopleDocumentFileOut>(res);
}

export async function listPeopleDocumentFiles(
  documentId: number,
  includeInactive = false,
): Promise<PeopleDocumentFileOut[]> {
  const res = await fetchWithTenant(
    `${API_BASE}/people-documents/${documentId}/files${includeInactive ? "?include_inactive=true" : ""}`,
  );
  return handle<PeopleDocumentFileOut[]>(res);
}

/** Authenticated download for People document file preview (tenant cookie + Host header). */
export async function getPeopleDocumentFileObjectUrl(
  documentId: number,
  fileId: number,
  includeInactive = false,
): Promise<string> {
  const res = await fetchWithTenant(
    `${API_BASE}/people-documents/${documentId}/files/${fileId}/download${includeInactive ? "?include_inactive=true" : ""}`,
  );
  if (!res.ok) {
    throw new Error("File not found");
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

/** Archived hire packet file (authenticated blob URL for in-app preview). */
export async function getPeopleHirePacketFileObjectUrl(personId: number, fileId: string): Promise<string> {
  const url = new URL(`${API_BASE}/people/${personId}/hire-packets/file`, window.location.origin);
  url.searchParams.set("file_id", fileId);
  const res = await fetchWithTenant(url.toString());
  if (!res.ok) {
    throw new Error("File not found");
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export type PeopleHirePacket = {
  id: number;
  source_application_id: number;
  application_type: string | null;
  requested_role_code: string | null;
  submitted_at: string | null;
  approved_at: string | null;
  approved_by_user_id: number | null;
  packet: Record<string, unknown>;
  locked: boolean;
};

export async function listPeopleHirePackets(personId: number): Promise<PeopleHirePacket[]> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/hire-packets`);
  return handle<PeopleHirePacket[]>(res);
}

export async function requestPeopleDocuments(
  personId: number,
  body: { doc_types: string[]; subject: string; body: string },
): Promise<{ documents_touched: number[]; upload_link: string | null; email_sent: boolean; email_error: string | null }> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/request-documents`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle(res);
}

export type PeopleDocumentUploadSession = {
  person_id: number;
  person_name: string;
  items: { document_id: number; doc_type: string; title: string | null; review_status: string }[];
};

export async function getPeopleDocumentUploadSession(token: string): Promise<PeopleDocumentUploadSession> {
  const qs = new URLSearchParams({ token });
  const res = await fetchWithTenant(`${API_BASE}/people-document-upload/session?${qs}`);
  return handle<PeopleDocumentUploadSession>(res);
}

export async function uploadPeopleDocumentViaToken(params: {
  token: string;
  documentId: number;
  file: File;
}): Promise<{ document_id: number; file_id: number; review_status: string }> {
  const qs = new URLSearchParams({ token: params.token, document_id: String(params.documentId) });
  const fd = new FormData();
  fd.append("file", params.file);
  const res = await fetchWithTenant(`${API_BASE}/people-document-upload/upload?${qs}`, {
    method: "POST",
    body: fd,
  });
  return handle(res);
}

export type PeopleDocumentReviewAction = "ACCEPT" | "CLEAR" | "REJECT";

export async function acceptPeopleDocument(documentId: number): Promise<PeopleDocumentOut> {
  return reviewPeopleDocument(documentId, "ACCEPT");
}

export async function reviewPeopleDocument(
  documentId: number,
  action: PeopleDocumentReviewAction,
): Promise<PeopleDocumentOut> {
  const res = await fetchWithTenant(`${API_BASE}/people-documents/${documentId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  return handle<PeopleDocumentOut>(res);
}

export function isApplicationClosedApiError(err: unknown): boolean {
  if (!(err instanceof Error)) return false;
  const status = (err as Error & { status?: number }).status;
  if (status === 410) return true;
  return /This application is closed|already been processed/i.test(err.message);
}

export async function patchPersonWorkspaceCore(
  personId: number,
  payload: PeopleCorePatchPayload,
): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PeoplePatchResult>(res);
}

export async function suspendPersonWorkspace(
  personId: number,
  reason: string,
): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/suspend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason }),
  });
  return handle<PeoplePatchResult>(res);
}

export async function disablePersonWorkspace(
  personId: number,
  reason: string,
): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/disable`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason }),
  });
  return handle<PeoplePatchResult>(res);
}

export async function reactivatePersonWorkspace(
  personId: number,
  reason?: string | null,
): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/reactivate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason: reason ?? null }),
  });
  return handle<PeoplePatchResult>(res);
}

export type PersonApplicationDocumentRequestPayload = {
  doc_types: string[];
  subject: string;
  body: string;
};

export type PersonApplicationDocumentRequestResult = {
  email_sent: boolean;
  email_error?: string | null;
};

/** Admin: combined document request email + rotate applicant resume token. */
export async function requestPersonApplicationDocuments(
  applicationId: number,
  payload: PersonApplicationDocumentRequestPayload,
): Promise<PersonApplicationDocumentRequestResult> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${applicationId}/request-documents`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return handle<PersonApplicationDocumentRequestResult>(res);
}

/** Admin: upload a step-4 document on behalf of the applicant. */
export async function adminUploadPersonApplicationDocument(params: {
  applicationId: number;
  docType: string;
  file: File;
}): Promise<ApplicantApplication> {
  const form = new FormData();
  form.append("doc_type", params.docType);
  form.append("file", params.file);
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${params.applicationId}/document-upload`,
    { method: "POST", body: form },
  );
  return handle<ApplicantApplication>(res);
}

/** Admin: mark document accepted or clear acceptance. */
export async function setPersonApplicationDocumentAccepted(params: {
  applicationId: number;
  docType: string;
  accepted: boolean;
}): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${params.applicationId}/documents/accept`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_type: params.docType, accepted: params.accepted }),
    },
  );
  return handle<ApplicantApplication>(res);
}

export async function patchPersonApplicationReviewFields(
  applicationId: number,
  payload: PersonApplicationReviewPatchPayload,
): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${applicationId}/review-fields`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return handle<ApplicantApplication>(res);
}

/** Fetch application file (DL or document) for admin review. Returns object URL for preview. */
export async function getAdminApplicationFileUrl(applicationId: number, fileId: string): Promise<string> {
  const url = new URL(`${API_BASE}/application-onboarding/applications/${applicationId}/file`, window.location.origin);
  url.searchParams.set("file_id", fileId);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  if (!res.ok) throw new Error("File not found");
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export type CombinedDriverApproveReadiness = {
  applies: boolean;
  ready: boolean;
  blocking_code?: string | null;
  detail?: string | null;
};

/** Combined + DRIVER+DRIVER + SUBMITTED: whether required in-page setup is complete (Approve allowed). */
export async function getCombinedDriverApproveReadiness(
  applicationId: number,
): Promise<CombinedDriverApproveReadiness> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${applicationId}/combined-approve-readiness`,
  );
  return handle<CombinedDriverApproveReadiness>(res);
}

export async function approvePersonApplicationForAdmin(id: number): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}/approve`, {
    method: "POST",
  });
  return handle<ApplicantApplication>(res);
}

/** Segmented mode: HR's final Approve (People -> New hire). Creates the Person ACTIVE with the assigned role. */
export async function hrApprovePersonApplicationForAdmin(id: number): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}/hr-approve`, {
    method: "POST",
  });
  return handle<ApplicantApplication>(res);
}

export async function rejectPersonApplicationForAdmin(
  id: number,
  payload: PersonApplicationRejectRequest,
): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}/reject`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<ApplicantApplication>(res);
}

export async function completePersonApplicationOnboarding(id: number): Promise<ApplicantApplication> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}/complete-onboarding`, {
    method: "POST",
  });
  return handle<ApplicantApplication>(res);
}

/** Combined-mode driver compensation (payees + compensation_profiles). */
export type PersonCompensationSetupOut = {
  payee_id: number | null;
  worker_type: string | null;
  gross_calc_type: string | null;
  percent_rate: string | null;
  cpm_loaded: string | null;
  cpm_empty: string | null;
  hourly_rate: string | null;
  salary_amount: string | null;
  flat_amount: string | null;
  settlement_frequency: string | null;
  pay_weeks_behind?: number | null;
  participates_in_fuel_discount_program: boolean;
  dispatch_fee_enabled: boolean;
  dispatch_fee_rate: string;
  dispatch_fee_basis: string;
  employment_relationship_type: string | null;
  effective_from?: string | null;
};

export type PersonCompensationSetupWrite = {
  effective_from?: string | null;
  gross_calc_type: "CPM" | "PERCENT_REVENUE" | "FLAT_PER_LOAD" | "HOURLY" | "SALARY";
  percent_rate?: string | null;
  cpm_loaded?: string | null;
  cpm_empty?: string | null;
  hourly_rate?: string | null;
  salary_amount?: string | null;
  flat_amount?: string | null;
  settlement_frequency: string;
  pay_weeks_behind?: number | null;
  participates_in_fuel_discount_program: boolean;
  dispatch_fee_enabled: boolean;
  dispatch_fee_rate: string;
  dispatch_fee_basis: string;
};

export async function getApplicationCompensationSetup(
  applicationId: number,
): Promise<PersonCompensationSetupOut> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${applicationId}/compensation-setup`,
  );
  return handle<PersonCompensationSetupOut>(res);
}

export async function putApplicationCompensationSetup(
  applicationId: number,
  payload: PersonCompensationSetupWrite,
): Promise<PersonCompensationSetupOut> {
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applications/${applicationId}/compensation-setup`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return handle<PersonCompensationSetupOut>(res);
}

/** People workspace: same payload/read model as onboarding compensation (payees + compensation_profiles). */
export async function getPersonWorkspaceCompensationSetup(personId: number): Promise<PersonCompensationSetupOut> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/compensation-setup`);
  return handle<PersonCompensationSetupOut>(res);
}

export async function patchPersonWorkspaceCompensationSetup(
  personId: number,
  payload: PersonCompensationSetupWrite,
): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/compensation-setup`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PeoplePatchResult>(res);
}

export type PersonSetupUiMode = "combined" | "segmented";

export async function patchPersonSetupUiMode(person_setup_ui_mode: PersonSetupUiMode): Promise<{ person_setup_ui_mode: string }> {
  const res = await fetchWithTenant(`${API_BASE}/admin/person-setup-ui-mode`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ person_setup_ui_mode }),
  });
  return handle<{ person_setup_ui_mode: string }>(res);
}

// ---- Company email: the company's own mailboxes, module mapping, access (owner 2026-12-12) ----

export type CompanyMailbox = {
  id: number;
  sender_name: string | null;
  sender_email: string;
  description: string | null;
  provider: string | null;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  encryption: "starttls" | "ssl";
  has_password: boolean;
  config_version: number;
  status: "NOT_TESTED" | "READY" | "FAILED";
  verified: boolean;
  is_active: boolean;
  usable: boolean;
  last_tested_at: string | null;
  last_success_at: string | null;
  last_test_recipient: string | null;
  last_test_error: string | null;
};

export type CompanyMailboxInput = {
  sender_name: string | null;
  sender_email: string;
  description: string | null;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  encryption: string;
  smtp_password: string | null;
  expected_version?: number | null;
};

export type CompanyEmailOverview = {
  mailboxes: CompanyMailbox[];
  purposes: { code: string; label: string }[];
  mappings: Record<string, number>;
};

export type MailboxAccessPerson = { person_id: number; name: string; granted_at: string };

const COMPANY_EMAIL = `${API_BASE}/admin/company-email`;

async function companyEmailCall<T>(path: string, method: string, body?: unknown): Promise<T> {
  const res = await fetchWithTenant(`${COMPANY_EMAIL}${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 204) return undefined as T;
  return handle<T>(res);
}

// ---- Unified company email (em03): settings, Action Required, resend, history ----
export type EmailDiscovery = { provider: string; host: string; port: number; security: string; hint: string; source: string };
export type EmailAccount = {
  id: number; email_address: string; lifecycle: string; is_master: boolean; health: string | null; last_error_class: string | null; last_ok_at: string | null;
  host: string | null; port: number | null; security: string | null; ready: boolean; status: "ok" | "bad" | "off"; departments: string[];
  transport: "smtp" | "gmail_api" | "graph" | null; auth: "password" | "oauth2" | null;
};
export type EmailSettingsOverview = { mailboxes: EmailAccount[]; modules: { code: string; label: string }[]; paused: boolean; oauth?: { google: boolean; microsoft: boolean } };
export type EmailAccountBody = { email: string; password: string; host: string; port: number; security: "starttls" | "tls"; departments: string[]; is_master: boolean };
export type EmailSaveResult = { ok: boolean; error_class: string | null; mailbox_id: number; moved: string[] };
export type EmailRecipientOutcome = { kind: string; address: string; outcome: string; required: boolean; code: string | null };
export type EmailActionItem = {
  id: number; business_event_key: string; module: string; source_type: string; source_id: string; template_key: string; state: string;
  state_reason: string | null; required_outstanding: number; resend_seq: number; attempt_count: number; created_at: string;
  finished_at: string | null; next_attempt_at: string | null; sender_address: string; recipients: EmailRecipientOutcome[] | null; last_error: string | null;
};
export type EmailActionRequired = {
  counts: Record<string, number>; items: EmailActionItem[]; reported_not_received: EmailActionItem[];
};
export type EmailHistory = { business_event_key: string; requests: (EmailActionItem & { attempts: Record<string, unknown>[] })[] };

async function emailCall<T>(path: string, method: string, body?: unknown): Promise<T> {
  const res = await fetchWithTenant(`${API_BASE}/email${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return handle<T>(res);
}
export type EmailOAuthStartBody = { provider: "google" | "microsoft"; email: string; departments: string[]; is_master: boolean; mailbox_id: number | null };
export const emailOAuthStart = (body: EmailOAuthStartBody) => emailCall<{ url: string }>("/oauth/start", "POST", body);
export const emailDiscover = (address: string) => emailCall<EmailDiscovery>("/discover", "POST", { address });
export const emailOverview = () => emailCall<EmailSettingsOverview>("/overview", "GET");
export const emailCreateAccount = (body: EmailAccountBody) => emailCall<EmailSaveResult>("/accounts", "POST", body);
export const emailEditAccount = (id: number, body: EmailAccountBody) => emailCall<EmailSaveResult>(`/accounts/${id}`, "PUT", body);
export const emailTestAccount = (id: number) => emailCall<{ ok: boolean; error_class: string | null }>(`/mailboxes/${id}/test`, "POST");
export const emailDisable = (id: number) => emailCall<{ ok: boolean }>(`/mailboxes/${id}/disable`, "POST");
export const emailEnable = (id: number) => emailCall<{ ok: boolean }>(`/mailboxes/${id}/enable`, "POST");
export const emailDelete = (id: number) => emailCall<{ removed: boolean }>(`/mailboxes/${id}?confirm=true`, "DELETE");
export const emailActionRequired = (module?: string) => emailCall<EmailActionRequired>(`/action-required${module ? `?module=${encodeURIComponent(module)}` : ""}`, "GET");
export const emailHistory = (requestId: number) => emailCall<EmailHistory>(`/requests/${requestId}/history`, "GET");
export const emailResend = (requestId: number, reason: string, scope: "all" | "failed_only") =>
  emailCall<{ request_id: number }>(`/requests/${requestId}/resend`, "POST", { reason, scope });

export const getCompanyEmailOverview = () => companyEmailCall<CompanyEmailOverview>("/overview", "GET");
export const createCompanyMailbox = (body: CompanyMailboxInput) => companyEmailCall<CompanyMailbox>("/mailboxes", "POST", body);
export const updateCompanyMailbox = (id: number, body: CompanyMailboxInput) => companyEmailCall<CompanyMailbox>(`/mailboxes/${id}`, "PUT", body);
export const testCompanyMailbox = (id: number, recipient: string, expected_version: number) =>
  companyEmailCall<CompanyMailbox>(`/mailboxes/${id}/test`, "POST", { recipient, expected_version });
export const activateCompanyMailbox = (id: number) => companyEmailCall<CompanyMailbox>(`/mailboxes/${id}/activate`, "POST");
export const disableCompanyMailbox = (id: number) => companyEmailCall<CompanyMailbox>(`/mailboxes/${id}/disable`, "POST");
export const saveCompanyEmailMappings = (assignments: Record<string, number | null>) =>
  companyEmailCall<Record<string, number>>("/mappings", "PUT", { assignments });
export const getMailboxAccess = (id: number) => companyEmailCall<MailboxAccessPerson[]>(`/mailboxes/${id}/access`, "GET");
export const grantMailboxAccess = (id: number, personId: number) => companyEmailCall<void>(`/mailboxes/${id}/access/${personId}`, "PUT");
export const revokeMailboxAccess = (id: number, personId: number) => companyEmailCall<void>(`/mailboxes/${id}/access/${personId}`, "DELETE");
export const getPersonMailboxAccess = (personId: number) => companyEmailCall<CompanyMailbox[]>(`/people/${personId}/access`, "GET");
export const searchMailboxPeople = (q: string) =>
  companyEmailCall<{ person_id: number; name: string }[]>(`/people?q=${encodeURIComponent(q)}`, "GET");

export async function patchOperatingName(operating_name: string): Promise<{ operating_name: string | null }> {
  const res = await fetchWithTenant(`${API_BASE}/admin/operating-name`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ operating_name }),
  });
  return handle<{ operating_name: string | null }>(res);
}

export async function patchDocRequestLinkExpiryDays(days: number): Promise<{ doc_request_link_expiry_days: number }> {
  const res = await fetchWithTenant(`${API_BASE}/admin/doc-request-link-expiry`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ doc_request_link_expiry_days: days }),
  });
  return handle<{ doc_request_link_expiry_days: number }>(res);
}

/** Person work details (tenant admin + admin_sensitive). */
export type PersonWorkDetailsWrite = {
  employment_relationship_type: string;
  driver_operating_subtype: string;
  is_team_driver: boolean;
  team_role_type: string | null;
  provides_own_truck: boolean;
  provides_own_trailer: boolean;
  equipment_contribution_type: string;
  insurance_commercial_approved: boolean;
};

export type PersonWorkDetailsOut = PersonWorkDetailsWrite & {
  id: number;
  tenant_id: number;
  person_id: number;
  created_at: string;
  updated_at: string;
};

export type OoFuelPricingChoice = {
  /** NO_DISCOUNT | FULL_PROVIDER_DISCOUNT | FIXED_DISCOUNT | PERCENT_OF_PROVIDER_DISCOUNT */
  pricing_mode: string;
  fixed_discount_per_unit?: string | number | null;
  /** fraction 0..1 (0.20 = 20%) */
  percent_of_provider_discount?: string | number | null;
};

export type PersonEmploymentSetup = {
  employment_relationship_type: string;
  oo_fuel_pricing?: OoFuelPricingChoice | null;
};

/** Employment type (+ owner-operator fuel option) picked for this hire; kept on the application until approval. */
export async function getApplicationSetupEmployment(applicationId: number): Promise<PersonEmploymentSetup | null> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${applicationId}/setup-employment`);
  if (res.status === 404) {
    const text = await res.text();
    if (text.includes("Employment type not set")) return null;
    throw new Error(text || "Not found");
  }
  return handle<PersonEmploymentSetup>(res);
}

export async function putApplicationSetupEmployment(
  applicationId: number,
  payload: PersonEmploymentSetup,
): Promise<PersonEmploymentSetup> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${applicationId}/setup-employment`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PersonEmploymentSetup>(res);
}

export type PersonOoFuelPricing = {
  employment_relationship_type?: string | null;
  pricing?: OoFuelPricingChoice | null;
  effective_from?: string | null;
};

export async function getPersonOoFuelPricing(personId: number): Promise<PersonOoFuelPricing> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/oo-fuel-pricing`);
  return handle<PersonOoFuelPricing>(res);
}

export async function putPersonOoFuelPricing(personId: number, choice: OoFuelPricingChoice): Promise<PersonOoFuelPricing> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/oo-fuel-pricing`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(choice),
  });
  return handle<PersonOoFuelPricing>(res);
}

/**
 * Combined-mode Driver Setup kept on the application (JSON) until Approve: no Person exists before the final
 * approval (Onboarding MASTER §1.0). Returns null when nothing is saved yet.
 */
export async function getApplicationSetupWorkDetails(applicationId: number): Promise<PersonWorkDetailsWrite | null> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${applicationId}/setup-work-details`);
  if (res.status === 404) {
    const text = await res.text();
    if (text.includes("Work details not found")) return null;
    throw new Error(text || "Not found");
  }
  return handle<PersonWorkDetailsWrite>(res);
}

export async function putApplicationSetupWorkDetails(
  applicationId: number,
  payload: PersonWorkDetailsWrite,
): Promise<PersonWorkDetailsWrite> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${applicationId}/setup-work-details`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PersonWorkDetailsWrite>(res);
}

/**
 * People workspace: role-attached driver configuration (`person_work_details`).
 * Returns null when no row exists yet (person must exist).
 */
export async function getPersonWorkspaceDriverRoleConfiguration(
  personId: number,
): Promise<PersonWorkDetailsOut | null> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/driver-role-configuration`);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  const raw: unknown = await res.json();
  if (raw == null) return null;
  return raw as PersonWorkDetailsOut;
}

export async function patchPersonWorkspaceDriverRoleConfiguration(
  personId: number,
  payload: PersonWorkDetailsWrite,
): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/driver-role-configuration`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PeoplePatchResult>(res);
}

/** Get person application by invite token (used on OnboardingApplicantPage). */
export async function getPersonApplicationByOnboardingToken(token: string): Promise<PersonApplication> {
  return getApplicantApplication(token);
}

/** SSE URL for invite-token application change signals (EventSource; no custom headers). */
export function buildApplicantApplicationEventsUrl(onboardingToken: string): string {
  const url = new URL(
    `${API_BASE}/application-onboarding/applicant/application/events`,
    window.location.origin,
  );
  url.searchParams.set("token", onboardingToken);
  return url.toString().replace(window.location.origin, "");
}

/** Get person application by id and token (token is enough; appId unused). */
export async function getPersonApplication(_appId: number, token: string): Promise<PersonApplication> {
  return getApplicantApplication(token);
}

export async function updateApplicantApplication(
  token: string,
  payload: ApplicantApplicationUpdatePayload
): Promise<ApplicantApplication> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application`, window.location.origin);
  url.searchParams.set("token", token);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<ApplicantApplication>(res);
}

/** Save intake payload (step progress); used by OnboardingApplicantPage. */
export async function savePersonApplicationIntake(params: {
  appId: number;
  onboardingToken: string;
  intakePayload: Record<string, unknown>;
}): Promise<PersonApplication> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application/intake`, window.location.origin);
  url.searchParams.set("token", params.onboardingToken);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ intake_payload: params.intakePayload, submit: false }),
  });
  return handle<PersonApplication>(res);
}

/** Submit application with final intake payload; used by OnboardingApplicantPage. */
export async function submitPersonApplication(params: {
  appId: number;
  onboardingToken: string;
  intakePayload: Record<string, unknown>;
}): Promise<PersonApplication> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application/intake`, window.location.origin);
  url.searchParams.set("token", params.onboardingToken);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ intake_payload: params.intakePayload, submit: true }),
  });
  return handle<PersonApplication>(res);
}

export async function resetPersonApplicationDraft(params: {
  appId: number;
  onboardingToken: string;
}): Promise<PersonApplication> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application/reset`, window.location.origin);
  url.searchParams.set("token", params.onboardingToken);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
  });
  return handle<PersonApplication>(res);
}

export type DlCaptureLinkResult = {
  application_id: number;
  token: string;
  link: string;
  expires_at: string;
  emailed?: boolean;
  email_error?: string | null;
};

/** Issue restricted phone DL capture link (applicant invite token auth). */
export async function issueApplicantDlCaptureLink(onboardingToken: string): Promise<DlCaptureLinkResult> {
  const url = new URL(
    `${API_BASE}/application-onboarding/applicant/application/dl-capture-link`,
    window.location.origin,
  );
  url.searchParams.set("token", onboardingToken);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
  });
  return handle<DlCaptureLinkResult>(res);
}

/** Issue a new restricted capture token and email it to the applicant address in intake_payload. */
export async function emailApplicantDlCaptureLink(onboardingToken: string): Promise<DlCaptureLinkResult> {
  const url = new URL(
    `${API_BASE}/application-onboarding/applicant/application/dl-capture-link/email`,
    window.location.origin,
  );
  url.searchParams.set("token", onboardingToken);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
  });
  return handle<DlCaptureLinkResult>(res);
}

/** Upload DL file (front or back) for applicant; returns updated application with intake_payload. */
export async function uploadPersonApplicationDlFile(params: {
  appId: number;
  onboardingToken: string;
  docType: string;
  file: File;
}): Promise<{ file_id?: string; intake_payload?: Record<string, unknown>; license_extract_status?: string; sanitized_file_id?: string }> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application/dl-upload`, window.location.origin);
  url.searchParams.set("token", params.onboardingToken);
  const form = new FormData();
  form.append("doc_type", params.docType);
  form.append("file", params.file);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
    body: form,
  });
  const data = await handle<ApplicantApplication>(res);
  const fileMeta = (data.intake_payload as any)?.files?.[params.docType];
  const processedMeta = (data.intake_payload as any)?.files?.[`${params.docType}_PROCESSED`];
  const fileId = fileMeta?.file_id ?? fileMeta?.storage_key;
  const sanitizedFileId =
    fileMeta?.enh_file_id ??
    processedMeta?.enh_file_id ??
    processedMeta?.file_id ??
    processedMeta?.storage_key ??
    fileId;
  return {
    file_id: fileId,
    intake_payload: data.intake_payload as Record<string, unknown>,
    license_extract_status: (data.intake_payload as any)?.license_extract_status,
    sanitized_file_id: sanitizedFileId,
  };
}

/** Fetch applicant file (e.g. DL image) and return object URL for preview. */
export async function getPersonApplicationFileThumbnail(params: {
  appId: number;
  fileId: string;
  onboardingToken: string;
}): Promise<string> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application/file`, window.location.origin);
  url.searchParams.set("token", params.onboardingToken);
  url.searchParams.set("file_id", params.fileId);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  if (!res.ok) throw new Error("File not found");
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

/** Upload step-4 document (DOT medical, MVR, etc.) for applicant. Returns updated application. */
export async function uploadPersonApplicationDocument(params: {
  appId: number;
  onboardingToken: string;
  docType: string;
  file: File;
}): Promise<PersonApplication> {
  const url = new URL(`${API_BASE}/application-onboarding/applicant/application/document-upload`, window.location.origin);
  url.searchParams.set("token", params.onboardingToken);
  const form = new FormData();
  form.append("doc_type", params.docType);
  form.append("file", params.file);
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""), {
    method: "POST",
    body: form,
  });
  return handle<PersonApplication>(res);
}

/** Owner-Operator applicant: read a registration with the Asset AI reader (invite-token scoped; suggestions only). */
export async function readApplicantRegistration(params: { onboardingToken: string; kind: "truck" | "trailer"; file: File }) {
  const form = new FormData();
  form.append("kind", params.kind);
  form.append("file", params.file);
  const res = await fetchWithTenant(
    `${API_BASE}/application-onboarding/applicant/application/registration-read?token=${encodeURIComponent(params.onboardingToken)}`,
    { method: "POST", body: form },
  );
  return handle<RegistrationReadResult>(res);
}

export type ApplicationEquipment = {
  application_id: number;
  person_id: number;
  first_name: string;
  last_name: string;
  company_name: string | null;
  truck: {
    year: string | null; make: string | null; model: string | null;
    odometer_entered: string | null; odometer_unit_entered: string | null; current_odometer_km: number | null;
  };
  trailer: { year: string | null; make: string | null; model: string | null } | null;
  document_slots: string[];
};
/** Approved Owner-Operator applications' submitted equipment (read-only prefill source for the Assets create forms). */
export async function listApplicationEquipment() {
  const res = await fetchWithTenant(`${API_BASE}/trucks/application-equipment`);
  return handle<ApplicationEquipment[]>(res);
}

/** Attach an approved Owner-Operator application's file to a registered truck/trailer (no re-upload). */
export async function attachDocumentFromApplication(kind: "trucks" | "trailers", unitId: number, applicationId: number, slot: string) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${unitId}/documents/from-application`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ application_id: applicationId, slot }),
  });
  return handle<{ id: number; doc_type: string }>(res);
}

export type InviteCheckPerson = {
  id: number;
  name: string;
  employee_number?: number | null;
  employee_id?: string | null;
  status: string;
  termination_date?: string | null;
};

export type InviteCheckApplication = {
  id: number;
  status: string;
  rejection_reason?: string | null;
  reviewed_at?: string | null;
  submitted_at?: string | null;
};

export type InviteCheckSuggestion = { email: string; source: "person" | "login" | "application" };

export type InviteCheckResponse = {
  result: "clear" | "active_person" | "login_exists" | "former_person" | "open_application" | "rejected_application";
  person?: InviteCheckPerson | null;
  /** With active_person: that person's own open application, if any. */
  application?: InviteCheckApplication | null;
  /** With clear: an existing address one typo away from the one typed. */
  suggestion?: InviteCheckSuggestion | null;
};

/** Parse 409 detail from create-invite when lookup blocks after a race. */
export function parseInviteCreateConflict(error: unknown): InviteCheckResponse | null {
  const msg = error instanceof Error ? error.message : String(error ?? "");
  const trimmed = msg.trim();
  if (!trimmed.startsWith("{")) return null;
  try {
    const outer = JSON.parse(trimmed) as { detail?: unknown };
    const detail = outer.detail;
    if (detail && typeof detail === "object" && detail !== null && "result" in detail) {
      return detail as InviteCheckResponse;
    }
    if (typeof detail === "string" && detail.trim().startsWith("{")) {
      return JSON.parse(detail) as InviteCheckResponse;
    }
  } catch {
    return null;
  }
  return null;
}

export async function inviteCheck(params: {
  email?: string | null;
  phone?: string | null;
}): Promise<InviteCheckResponse> {
  const res = await fetchWithTenant(`${API_BASE}/admin/onboarding/invite-check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: params.email ?? null, phone: params.phone ?? null }),
  });
  return handle<InviteCheckResponse>(res);
}

export async function resendInviteLink(applicationId: number): Promise<OnboardingInviteLinkResponse> {
  const res = await fetchWithTenant(
    `${API_BASE}/admin/onboarding/applications/${applicationId}/resend-link`,
    { method: "POST" }
  );
  return handle<OnboardingInviteLinkResponse>(res);
}

export async function rejectApplicationAgain(
  applicationId: number,
  rejectionReason: string
): Promise<{ application_id: number; status: string; rejection_reason: string }> {
  const res = await fetchWithTenant(
    `${API_BASE}/admin/onboarding/applications/${applicationId}/reject-again`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rejection_reason: rejectionReason }),
    }
  );
  return handle(res);
}

/** Create onboarding invite link (admin). Returns link and optional email_sent/email_error. */
export type OnboardingInviteLinkRequest = {
  email?: string | null;
  phone?: string | null;
  application_type: string;
};
export type OnboardingInviteLinkResponse = {
  application_id: number;
  token: string;
  link: string;
  email_sent: boolean;
  email_error?: string | null;
};
/** Tenant admin: company profile. Includes completeness and fallback signals for document safety. */
export type CompanyProfile = {
  tenant_name: string;
  slug: string;
  timezone: string;
  base_currency: string;
  country_code: string | null;
  legal_name: string | null;
  operating_name?: string | null;
  street: string | null;
  city: string | null;
  region: string | null;
  postal: string | null;
  country: string | null;
  company_phone: string | null;
  company_email: string | null;
  usdot_number: string | null;
  mc_number: string | null;
  cvor_number: string | null;
  operator_license: string | null;
  hst_number: string | null;
  has_w9_file: boolean;
  setup_completed_at: string | null;
  has_business_address: boolean;
  has_company_phone: boolean;
  has_company_email: boolean;
  is_document_contact_complete: boolean;
  company_phone_is_fallback: boolean;
  company_email_is_fallback: boolean;
  address_is_fallback: boolean;
  /** Present when API returns tenant person setup mode (combined vs segmented). */
  person_setup_ui_mode?: PersonSetupUiMode | string;
  /** Days a document-request applicant link stays valid (1–90, default 21). */
  doc_request_link_expiry_days?: number;
};

export async function getCompanyProfile(): Promise<CompanyProfile> {
  const res = await fetchWithTenant(`${API_BASE}/admin/company-profile`);
  return handle<CompanyProfile>(res);
}

// ---- People: workspace login account (person-scoped; was /admin/users) ----

export type UserMember = {
  user_id: string;
  username: string;
  email: string;
  phone: string | null;
  access_level: string;  // READ_ONLY | FULL_ACCESS
  membership_status: string;
  joined_at: string;
  person_id?: number;
  workforce_display_name?: string | null;
};

export type SignInSecurity = {
  sign_in_status: string;
  all_clear: boolean;
  reasons: string[];
  trigger_sources: string[];
  timestamps: Record<string, string | null>;
  restriction_summary: Record<string, unknown>;
  lock_scope: Record<string, unknown>;
  note: string;
};

export async function resolvePersonFromPlatformUser(
  platformUserId: string,
): Promise<{ person_id: number | null }> {
  const res = await fetchWithTenant(
    `${API_BASE}/people/resolve-login-user/${encodeURIComponent(platformUserId)}`,
  );
  return handle<{ person_id: number | null }>(res);
}

export async function getPersonWorkspaceAccount(personId: number): Promise<UserMember> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account`);
  return handle<UserMember>(res);
}

export async function getPersonSignInSecurity(personId: number): Promise<SignInSecurity> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account/sign-in-security`);
  return handle<SignInSecurity>(res);
}

export async function unlockPersonSignIn(personId: number): Promise<{
  ok: boolean;
  cleared: unknown;
  state_after: unknown;
  note: string;
  operator_message?: string;
}> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account/unlock-sign-in`, {
    method: "POST",
  });
  return handle<{
    ok: boolean;
    cleared: unknown;
    state_after: unknown;
    note: string;
    operator_message?: string;
  }>(res);
}

export async function suspendPersonWorkspaceAccess(personId: number): Promise<{ ok: boolean; status: string }> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account/suspend`, {
    method: "POST",
  });
  return handle<{ ok: boolean; status: string }>(res);
}

export async function reactivatePersonWorkspaceAccess(personId: number): Promise<{ ok: boolean; status: string }> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account/reactivate`, {
    method: "POST",
  });
  return handle<{ ok: boolean; status: string }>(res);
}

export async function removePersonWorkspaceAccess(personId: number): Promise<{ ok: boolean; message: string }> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account/remove-workspace-access`, {
    method: "POST",
  });
  return handle<{ ok: boolean; message: string }>(res);
}

export async function patchPersonWorkspaceAccessLevel(
  personId: number,
  access_level: string,
): Promise<{ ok: boolean; access_level: string }> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/account/access-level`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ access_level }),
  });
  return handle<{ ok: boolean; access_level: string }>(res);
}

// ---- Tenant admin: email config (primary mailbox) ----

export type EmailConfig = {
  id: number;
  tenant_id: number;
  email_address: string;
  display_name: string | null;
  mailbox_type: string;
  provider_name: string | null;
  connection_mode: string;
  is_primary: boolean;
  is_active: boolean;
  inbound_enabled: boolean;
  outbound_enabled: boolean;
  status: string;
  imap_host: string | null;
  imap_port: number | null;
  imap_username: string | null;
  imap_security?: string | null;
  smtp_host: string | null;
  smtp_port: number | null;
  smtp_username: string | null;
  smtp_security?: string | null;
  reply_to?: string | null;
  use_ssl: boolean | null;
  use_tls: boolean | null;
  oauth_provider: string | null;
  oauth_account_email: string | null;
  connection_status?: string | null;
  last_tested_at: string | null;
  last_test_status: string | null;
  last_inbound_test_at?: string | null;
  last_outbound_test_at?: string | null;
  last_error_code: string | null;
  last_error_message: string | null;
  /** Last successful IMAP sync (Other provider) or Gmail delta (ISO). */
  last_inbound_sync_at?: string | null;
  last_sync_status?: string | null;
  last_sync_error?: string | null;
  imap_uidvalidity?: number | null;
  imap_last_seen_uid?: number | null;
  gmail_history_cursor_present?: boolean | null;
  gmail_watch_active?: boolean | null;
  gmail_watch_expires_at?: string | null;
  last_gmail_webhook_at?: string | null;
  /** Server has GMAIL_PUBSUB_TOPIC_NAME (platform ops). */
  gmail_pubsub_topic_configured?: boolean | null;
  /** True only when push path is viable end-to-end per server checks (not “OAuth OK”). */
  gmail_automatic_ingestion_ready?: boolean | null;
  gmail_automatic_ingestion_blockers?: string[] | null;
  gmail_automatic_ingestion_warnings?: string[] | null;
  /** Microsoft 365 Graph (when primary is OAuth Microsoft account). */
  ms_graph_subscription_id?: string | null;
  ms_graph_subscription_status?: string | null;
  ms_graph_subscription_expiration_at?: string | null;
  ms_graph_delta_cursor_present?: boolean | null;
  ms_graph_last_notification_at?: string | null;
  ms_graph_last_delta_sync_at?: string | null;
  ms_graph_last_sync_status?: string | null;
  ms_graph_last_sync_error?: string | null;
  created_at: string;
  updated_at: string;
};

export type GmailIngestionHealth = {
  oauth_connected: boolean;
  gmail_pubsub_topic_configured: boolean;
  history_cursor_present: boolean;
  watch_registered_and_valid: boolean;
  watch_expires_at: string | null;
  last_webhook_at: string | null;
  last_delta_sync_at: string | null;
  automatic_ingestion_ready: boolean;
  blockers: string[];
  warnings: string[];
  proof_steps: string[];
};

export type EmailConfigUpdatePayload = {
  email_address: string;
  display_name?: string | null;
  reply_to?: string | null;
  mailbox_type?: string;
  provider_name?: string | null;
  connection_mode?: string;
  inbound_enabled?: boolean;
  outbound_enabled?: boolean;
  is_primary?: boolean;
  imap_host?: string | null;
  imap_port?: number | null;
  imap_username?: string | null;
  imap_password?: string | null;
  imap_security?: string | null;
  smtp_host?: string | null;
  smtp_port?: number | null;
  smtp_username?: string | null;
  smtp_password?: string | null;
  smtp_security?: string | null;
  use_ssl?: boolean | null;
  use_tls?: boolean | null;
  oauth_provider?: string | null;
  oauth_account_email?: string | null;
  oauth_access_token?: string | null;
  oauth_refresh_token?: string | null;
};

export type EmailIntakeReviewCard = {
  id: number;
  primary_code: string;
  detail_json: Record<string, unknown> | null;
  status: string;
  claimed_by_tenant_user_id: number | null;
  claimed_at: string | null;
  resolved_at: string | null;
  dismissed_at: string | null;
};

export type InboxThreadListItem = {
  id: number;
  provider: string;
  subject: string | null;
  participants_json: unknown;
  snippet: string | null;
  last_message_at: string | null;
  message_count: number;
  unread_count: number;
  linked_load_id: number | null;
  intake_bucket: string;
  confidence_level: string | null;
  confidence_score: number | null;
  routing_reason: string | null;
  status: string;
  created_at: string;
  updated_at: string;
  linked_load_number?: string | null;
  linked_trip_number?: string | null;
  linked_broker_name?: string | null;
  pickup_delivery_summary?: string | null;
  intake_review?: EmailIntakeReviewCard | null;
};

export type InboxThreadDetail = InboxThreadListItem;

export type EmailIntakeReviewRow = EmailIntakeReviewCard & {
  tenant_id: number;
  email_thread_id: number;
  last_routing_reason_snapshot: string | null;
  created_at: string;
  updated_at: string;
};

export type EmailIntakeReviewEventRow = {
  id: number;
  event_type: string;
  actor_kind: string;
  actor_tenant_user_id: number | null;
  actor_platform_user_id: string | null;
  old_value_json: Record<string, unknown> | null;
  new_value_json: Record<string, unknown> | null;
  reason_code: string | null;
  payload_note: string | null;
  created_at: string;
};

export type EmailIntakeReviewBundle = {
  review: EmailIntakeReviewRow | null;
  events: EmailIntakeReviewEventRow[];
};

export type InboxMessageAttachmentItem = {
  id: number;
  filename: string | null;
  mime_type: string | null;
  size_bytes: number | null;
  is_inline: boolean;
  download_status: string;
  external_attachment_id: string;
};

export type InboxMessageItem = {
  id: number;
  thread_id: number;
  provider: string;
  external_message_id: string;
  external_thread_id: string;
  direction: string | null;
  from_email: string | null;
  to_json: unknown;
  cc_json: unknown;
  bcc_json: unknown;
  subject: string | null;
  sent_at: string | null;
  received_at: string | null;
  snippet: string | null;
  body_text: string | null;
  body_html: string | null;
  has_attachments: boolean;
  extraction_status: string | null;
  created_at: string;
  updated_at: string;
  attachments?: InboxMessageAttachmentItem[];
};

export type InboxThreadListResponse = {
  items: InboxThreadListItem[];
  page: number;
  size: number;
  total: number;
};

export async function getPrimaryEmailConfig(): Promise<EmailConfig | null> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/primary`);
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Failed to load email config");
  return data as EmailConfig | null;
}

export async function updatePrimaryEmailConfig(payload: EmailConfigUpdatePayload): Promise<EmailConfig> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/primary`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<EmailConfig>(res);
}

export async function testPrimaryEmailConfig(): Promise<{
  ok: boolean;
  status: string;
  direction?: string | null;
  message?: string;
  last_tested_at?: string;
}> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/primary/test`, { method: "POST" });
  return handle(res);
}

export async function testPrimaryEmailInbound(): Promise<{
  ok: boolean;
  status: string;
  direction?: string | null;
  message?: string;
  last_tested_at?: string;
}> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/primary/test-inbound`, { method: "POST" });
  return handle(res);
}

export async function testPrimaryEmailOutbound(): Promise<{
  ok: boolean;
  status: string;
  direction?: string | null;
  message?: string;
  last_tested_at?: string;
}> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/primary/test-outbound`, { method: "POST" });
  return handle(res);
}

export async function syncOtherImapNow(maxMessages = 50): Promise<{
  ok: boolean;
  tenant_id: number;
  provider: string;
  threads_upserted: number;
  messages_upserted: number;
  attachments_upserted: number;
  uids_fetched: number;
}> {
  const res = await fetchWithTenant(
    `${API_BASE}/admin/email-config/other/sync-now?max_messages=${maxMessages}`,
    { method: "POST" },
  );
  return handle(res);
}

export async function disconnectPrimaryEmailConfig(): Promise<{ ok: boolean; message: string }> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/primary/disconnect`, { method: "POST" });
  return handle<{ ok: boolean; message: string }>(res);
}

export async function registerGmailWatch(): Promise<{
  ok: boolean;
  historyId?: string | null;
  gmail_watch_expires_at?: string | null;
}> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/gmail/register-watch`, { method: "POST" });
  return handle(res);
}

export async function renewGmailWatch(force = false): Promise<{
  ok: boolean;
  skipped?: string;
  gmail_watch_expires_at?: string | null;
  renew_within_hours?: number;
  historyId?: string | null;
}> {
  const q = force ? "?force=true" : "";
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/gmail/renew-watch${q}`, { method: "POST" });
  return handle(res);
}

export async function syncGmailNow(maxThreads = 30): Promise<{
  ok: boolean;
  tenant_id: number;
  provider: string;
  threads_scanned: number;
  threads_upserted: number;
  messages_upserted: number;
  attachments_upserted: number;
  history_pages?: number;
  last_sync_at?: string | null;
}> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/gmail/sync-now?max_threads=${maxThreads}`, {
    method: "POST",
  });
  return handle(res);
}

export async function getGmailIngestionHealth(): Promise<GmailIngestionHealth> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/gmail/ingestion-health`);
  return handle<GmailIngestionHealth>(res);
}

export async function getMicrosoftOAuthStatus(): Promise<{ oauth_configured: boolean }> {
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/microsoft/oauth-status`);
  return handle<{ oauth_configured: boolean }>(res);
}

export async function renewMicrosoftSubscription(force = false): Promise<{ ok: boolean; renewed: boolean }> {
  const q = force ? "?force=true" : "";
  const res = await fetchWithTenant(`${API_BASE}/admin/email-config/microsoft/renew-subscription${q}`, {
    method: "POST",
  });
  return handle<{ ok: boolean; renewed: boolean }>(res);
}

export async function syncMicrosoftNow(maxPages = 25): Promise<{
  ok: boolean;
  tenant_id: number;
  provider: string;
  messages_processed: number;
  delta_pages: number;
  delta_cursor_advanced: boolean;
}> {
  const res = await fetchWithTenant(
    `${API_BASE}/admin/email-config/microsoft/sync-now?max_pages=${maxPages}`,
    { method: "POST" },
  );
  return handle(res);
}

/** Same delta sync as Pub/Sub push; `email_inbox` entitlement. Fallback only — production uses Gmail push. */
export async function pullGmailDeltaFromInbox(maxThreads = 30): Promise<{
  ok: boolean;
  tenant_id: number;
  provider: string;
  threads_scanned: number;
  threads_upserted: number;
  messages_upserted: number;
  attachments_upserted: number;
  history_pages?: number;
  last_sync_at?: string | null;
}> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/gmail/pull-delta?max_threads=${maxThreads}`, {
    method: "POST",
  });
  return handle(res);
}

export async function listEmailThreads(params?: {
  status?: string;
  provider?: string;
  intake_bucket?: string;
  page?: number;
  size?: number;
}): Promise<InboxThreadListResponse> {
  const usp = new URLSearchParams();
  if (params?.status) usp.set("status", params.status);
  if (params?.provider) usp.set("provider", params.provider);
  if (params?.intake_bucket) usp.set("intake_bucket", params.intake_bucket);
  if (params?.page) usp.set("page", String(params.page));
  if (params?.size) usp.set("size", String(params.size));
  const q = usp.toString();
  const res = await fetchWithTenant(`${API_BASE}/email-threads${q ? `?${q}` : ""}`);
  return handle<InboxThreadListResponse>(res);
}

export async function getEmailThread(threadId: number): Promise<InboxThreadDetail> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}`);
  return handle<InboxThreadDetail>(res);
}

export async function getEmailThreadIntakeReview(threadId: number): Promise<EmailIntakeReviewBundle> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/intake-review`);
  return handle<EmailIntakeReviewBundle>(res);
}

export async function getEmailThreadMessages(threadId: number): Promise<InboxMessageItem[]> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/messages`);
  return handle<InboxMessageItem[]>(res);
}

export async function disregardEmailThread(threadId: number): Promise<InboxThreadDetail> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/disregard`, { method: "POST" });
  return handle<InboxThreadDetail>(res);
}

export async function recomputeEmailThreadIntake(threadId: number): Promise<InboxThreadDetail> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/recompute-intake`, { method: "POST" });
  return handle<InboxThreadDetail>(res);
}

export async function uploadPdfToEmailThread(threadId: number, file: File): Promise<InboxThreadDetail> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/upload-pdf`, {
    method: "POST",
    body: form,
  });
  return handle<InboxThreadDetail>(res);
}

export type EmailThreadActionLoadSummary = {
  id: number;
  load_number: string;
  status: string;
};

export type EmailThreadDraftOrLinkResult = {
  thread: InboxThreadDetail;
  load: EmailThreadActionLoadSummary;
};

export async function createDraftLoadFromEmailThread(threadId: number): Promise<EmailThreadDraftOrLinkResult> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/create-draft-load`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  return handle<EmailThreadDraftOrLinkResult>(res);
}

export async function linkLoadToEmailThread(threadId: number, loadId: number): Promise<EmailThreadDraftOrLinkResult> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/link-load`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ load_id: loadId }),
  });
  return handle<EmailThreadDraftOrLinkResult>(res);
}

/** Duplicate review: link thread to suggested prior load (or same id as review detail). */
export async function duplicateIntakeReviewLinkPrior(
  threadId: number,
  body: { prior_load_id?: number | null } = {},
): Promise<EmailThreadDraftOrLinkResult> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/intake-review/duplicate/link-prior`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prior_load_id: body.prior_load_id ?? null }),
  });
  return handle<EmailThreadDraftOrLinkResult>(res);
}

export async function duplicateIntakeReviewConfirm(threadId: number, note?: string | null): Promise<EmailIntakeReviewRow> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/intake-review/duplicate/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ note: note ?? null }),
  });
  return handle<EmailIntakeReviewRow>(res);
}

export async function duplicateIntakeReviewDismissFalsePositive(
  threadId: number,
  note?: string | null,
): Promise<EmailIntakeReviewRow> {
  const res = await fetchWithTenant(
    `${API_BASE}/email-threads/${threadId}/intake-review/duplicate/dismiss-false-positive`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ note: note ?? null }),
    },
  );
  return handle<EmailIntakeReviewRow>(res);
}

/** Resolve intake review — reason_code must be from shared JSON resolve.write set. */
export async function resolveEmailThreadIntakeReview(
  threadId: number,
  body: { reason_code: string; note?: string | null },
): Promise<EmailIntakeReviewRow> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/intake-review/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason_code: body.reason_code, note: body.note ?? null }),
  });
  return handle<EmailIntakeReviewRow>(res);
}

/** Dismiss intake review — reason_code from shared dismiss.write set. */
export async function dismissEmailThreadIntakeReview(
  threadId: number,
  body: { reason_code: string; note?: string | null },
): Promise<EmailIntakeReviewRow> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/intake-review/dismiss`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason_code: body.reason_code, note: body.note ?? null }),
  });
  return handle<EmailIntakeReviewRow>(res);
}

/** Reopen closed intake review — reason_code from shared reopen.write set. */
export async function reopenEmailThreadIntakeReview(
  threadId: number,
  body: { reason_code: string; note?: string | null },
): Promise<EmailIntakeReviewRow> {
  const res = await fetchWithTenant(`${API_BASE}/email-threads/${threadId}/intake-review/reopen`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason_code: body.reason_code, note: body.note ?? null }),
  });
  return handle<EmailIntakeReviewRow>(res);
}

// Tenant-admin password reset removed: password management remains platform-side.

export async function acceptInvite(payload: { token: string; new_password: string }): Promise<{
  ok: boolean;
  message: string;
  workspace_url?: string;
}> {
  const res = await fetchWithTenant(`${API_BASE}/auth/accept-invite`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<{ ok: boolean; message: string; workspace_url?: string }>(res);
}

export async function createOnboardingInviteLink(params: OnboardingInviteLinkRequest): Promise<OnboardingInviteLinkResponse> {
  const res = await fetchWithTenant(`${API_BASE}/admin/onboarding/invite-link`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: params.email ?? undefined,
      phone: params.phone ?? undefined,
      application_type: params.application_type || "DRIVER",
    }),
  });
  return handle<OnboardingInviteLinkResponse>(res);
}

// ---- Types ----
export type Me = {
  user_id: number | null;
  tenant_id: number;
  roles: string[];
  /** full | setup | suspended | closed (display only; the backend enforces it on every request). */
  access_mode?: "full" | "setup" | "suspended" | "closed";
  requires_account_setup?: boolean;
  account_setup_missing?: string[];
  country_code?: string | null;
  tenant_slug?: string | null;
};

export type RecoveryStatus = {
  mode: "full" | "setup" | "suspended" | "closed";
  general_status: string;
  company: string;
  message: string;
  actions: { kind: "review" | "reactivation" | "setup"; label: string }[];
  support_email: string;
  support_phone: string | null;
  billing_guidance: string;
};

export async function getRecoveryStatus() {
  return handle<RecoveryStatus>(await fetchWithTenant(`/api/v1/recovery/status`));
}

export async function sendRecoveryRequest(kind: "review" | "reactivation" | "plan" | "payment") {
  return handle<{ ok: boolean; message: string }>(
    await fetchWithTenant(`/api/v1/recovery/request`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind }) })
  );
}

export type SlugAvailabilityResponse = {
  available: boolean;
  slug: string;
  suggestions?: string[] | null;
};

export type SignupFieldAvailabilityResponse = {
  available: boolean;
  normalized: string;
};

export type SignupAddress = {
  street: string;
  city: string;
  region: string;
  postal: string;
  country: string;
};

export type SignupPayload = {
  first_name: string;
  last_name: string;
  email: string;
  confirm_email: string;
  mobile_phone: string;
  work_phone: string;
  address: SignupAddress;
  slug: string;
  plan: string;
  accept_terms: boolean;
  is_owner_or_admin: boolean;
};

export type SignupResponse = {
  success: boolean;
  requires_otp?: boolean;
  tenant_slug?: string;
  redirect_url?: string;
  message?: string;
  user_id?: number;
  tenant_id?: number;
  email?: string;
  debug_otp?: string | null;
  code?: string;
  next_step?: string;
};

export type VerifyOtpRequest = {
  email: string;
  otp: string;
  /** Chosen here (not at the signup form): /verify-otp is the only commit point. */
  password: string;
  confirm_password: string;
};

export type VerifyOtpResponse = {
  success: boolean;
  message: string;
  requires_company_setup: boolean;
  workspace_url: string;
  tenant_id?: number | null;
  slug?: string | null;
  verified?: boolean;
};

export type CompanySetupRequest = {
  legal_name?: string;
  address?: {
    street: string;
    city: string;
    region: string;
    postal: string;
    country: string;
  };
  save_for_later?: boolean;
  company_phone?: string;
  company_email?: string;
  usdot_number?: string;
  mc_number?: string;
  cvor_number?: string;
  operator_license?: string;
  hst_number?: string;
  w9_storage_key?: string;
  w9_original_filename?: string;
};

export type CompanySetupResponse = {
  tenant_status: string;
  db_status?: string | null;
  dashboard_url: string;
};

export type UploadedFileResponse = {
  storage_key: string;
  original_filename?: string | null;
  content_type?: string | null;
  file_size_bytes: number;
  sha256?: string;
};

export type PagedResponse<T> = {
  items: T[];
  page: number;
  size: number;
  total: number;
};

export type DashboardSummary = {
  active_loads: number;
  in_transit: number;
  delayed: number;
  delivered_today: number;
  miles_this_week: number;
  revenue_this_week: number;
  drivers_active: number;
  drivers_total: number;
  drivers?: Driver[];
};

export type Broker = {
  id: number;
  name: string;
  legal_name?: string | null;
  display_name?: string | null;
  mc_number?: string | null;
  dot_number?: string | null;
  scac?: string | null;
  phone?: string | null;
  phone_secondary?: string | null;
  email?: string | null;
  email_secondary?: string | null;
  website?: string | null;
  address_line1?: string | null;
  address_line2?: string | null;
  address_city?: string | null;
  address_region?: string | null;
  address_postal?: string | null;
  address_country?: string | null;
  classification_notes?: string | null;
  internal_notes?: string | null;
  notes?: string | null;
  is_active?: boolean;
  archived_at?: string | null;
  created_at?: string;
  updated_at?: string;
};

export type CustomsBrokerSummary = {
  id: number;
  legal_name: string;
  is_active: boolean;
  phone_primary?: string | null;
};

export type LoadCustomsSnapshot = {
  load_id: number;
  tenant_id: number;
  legal_name_snapshot?: string | null;
  address_line1_snapshot?: string | null;
  address_line2_snapshot?: string | null;
  city_snapshot?: string | null;
  admin_area_snapshot?: string | null;
  postal_code_snapshot?: string | null;
  country_code_snapshot?: string | null;
  phone_primary_snapshot?: string | null;
  phone_secondary_snapshot?: string | null;
  fax_snapshot?: string | null;
  generic_email_snapshot?: string | null;
  website_url_snapshot?: string | null;
  customs_broker_id_at_confirm?: number | null;
  confirmed_at: string;
};

/** Shape returned by the API — includes server-assigned fields. */
export type LoadStopRead = {
  id: number;
  load_id: number;
  stop_type: string;
  sequence: number;
  facility_name?: string | null;
  street?: string | null;
  city?: string | null;
  state_or_province?: string | null;
  postal_code?: string | null;
  country?: string | null;
  reference_number?: string | null;
  appointment_type?: string | null;
  appointment_date?: string | null;
  appointment_time_text?: string | null;
  scheduled_at?: string | null;
  arrived_at?: string | null;
  departed_at?: string | null;
  unloading_started_at?: string | null;
  unloading_completed_at?: string | null;
  notes?: string | null;
  commodity_notes?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
};

/** Backward-compat alias — use LoadStopRead for read paths, LoadStopWrite for write paths. */
export type LoadStop = LoadStopRead;

/** Shape sent to the API on create/update — no server-assigned fields. */
export type LoadStopWrite = {
  id?: number;
  stop_type: string;
  sequence: number;
  facility_name?: string | null;
  street?: string | null;
  city?: string | null;
  state_or_province?: string | null;
  postal_code?: string | null;
  country?: string | null;
  reference_number?: string | null;
  appointment_type?: string | null;
  appointment_date?: string | null;
  appointment_time_text?: string | null;
  notes?: string | null;
  commodity_notes?: string | null;
};

/** Payload shape for load create/update — stops use the write shape (no server-assigned stop fields). */
export type LoadWritePayload = Omit<Partial<Load>, "stops"> & { stops?: LoadStopWrite[] | null };

export type Load = {
  id: number;
  load_number: string | null;
  customs_broker_id?: number | null;
  customs_broker?: CustomsBrokerSummary | null;
  document_snapshot_confirmed_at?: string | null;
  document_snapshot_confirmed_by_user_id?: string | null;
  document_snapshot_version?: number;
  customs_snapshot?: LoadCustomsSnapshot | null;
  broker_load_reference?: string | null;
  /** Persisted load-level operational references. API field ``references`` (DB: operational_references). */
  references?: LoadDocumentParseReference[];
  broker_name_snapshot?: string | null;
  broker_contact_name_snapshot?: string | null;
  broker_contact_phone_snapshot?: string | null;
  broker_contact_extension_snapshot?: string | null;
  broker_contact_email_snapshot?: string | null;
  broker_id?: number | null;
  broker_contact_id?: number | null;
  person_id?: number | null;
  truck_id?: number | null;
  trailer_id?: number | null;
  pickup_date?: string | null;
  delivery_date?: string | null;
  pickup_time?: string | null;
  delivery_time?: string | null;
  pickup_location?: string | null;
  delivery_location?: string | null;
  mode?: string | null;
  equipment_type?: string | null;
  trailer_type?: string | null;
  trailer_size?: string | null;
  commodity?: string | null;
  estimated_weight?: number | null;
  hazmat_flag?: boolean | null;
  temperature_requirement?: string | null;
  pallet_case_count?: string | null;
  internal_notes?: string | null;
  rate?: number | null;
  currency?: "CAD" | "USD" | null;
  customer_rate?: number | null;
  /** GET enrichment: rate-con parse raw text from commercial evidence. */
  verification_extracted_text?: string | null;
  /** GET enrichment from the cancel audit event. Not a Load column. */
  cancel_reason?: string | null;
  cancelled_by?: string | null;
  cancelled_at?: string | null;
  /** GET enrichment from promotion-origin workspace draft_json. */
  parse_manual_override_keys?: string[];
  miles?: number | null;
  /** Denormalized from active dispatch trip; read-only in UI. */
  trip_number?: string | null;
  active_dispatch_trip_id?: number | null;
  /** Mirrored from trips when assigned; use trip workspace for operational view. */
  active_trip_id?: number | null;
  /** Open PLANNED TripLoad (Issue I13); not the ACTIVE-only active_trip_id mirror. */
  open_planned_trip_id?: number | null;
  open_planned_trip_number?: string | null;
  /** GET enrichment from the planned Trip's driver. Not a Load column. */
  open_planned_trip_driver_name?: string | null;
  /** GET enrichment from an open active TripLoad. Not copied onto the Load. */
  active_membership_trip_number?: string | null;
  active_membership_driver_name?: string | null;
  /** Open §9A Future Movement Plan (pre-Trip); not a trip number. */
  open_future_movement_plan_id?: number | null;
  custody_owner?: string | null;
  broker_match_method?: string | null;
  broker_match_confidence_tier?: string | null;
  broker_match_explanation?: string | null;
  review_required?: boolean;
  is_duplicate_of_load_id?: number | null;
  status: string;
  broker?: Broker | null;
  broker_contact?: {
    id: number;
    broker_id: number;
    name: string;
    phone?: string | null;
    extension?: string | null;
    email?: string | null;
  } | null;
  driver?: {
    id: number;
    first_name: string;
    last_name: string;
    phone?: string | null;
    email?: string | null;
  } | null;
  truck?: { id: number; unit_number: string } | null;
  trailer?: { id: number; unit_number: string; trailer_type?: string | null } | null;
  stops?: LoadStop[] | null;
  created_at?: string | null;
  updated_at?: string | null;
  /** Optimistic concurrency token; required on mutating requests (CAS). */
  concurrency_version?: number;
};

export type DriverSummary = {
  driver: {
    id: number;
    first_name: string;
    last_name: string;
    phone?: string | null;
    email?: string | null;
    license_number?: string | null;
    license_expiry?: string | null;
    notes?: string | null;
    is_active: boolean;
  };
  stats: {
    miles_this_week: number;
    revenue_this_week: number;
    active_loads: number;
  };
  upcoming_loads: Array<{
    id: number;
    load_number: string;
    trip_number?: string | null;
    pickup_date?: string | null;
    delivery_date?: string | null;
    pickup_location?: string | null;
    delivery_location?: string | null;
    status: string;
  }>;
};

export type FuelConnectionFieldDef = {
  key: string;
  label: string;
  type: string;
  required: boolean;
  secret: boolean;
};

export type FuelConnectionMethodDef = {
  connection_method: string;
  label: string;
  evidence_status: "evidenced" | "unverified" | string;
  selectable: boolean;
  live_adapter_implemented: boolean;
  test_connection_capability: boolean;
  sync_capability: boolean;
  scheduling_capability: boolean;
  fields: FuelConnectionFieldDef[];
};

export type FuelProviderCatalog = {
  provider_code: string;
  display_name: string;
  enabled: boolean;
  supported_connection_methods: string[];
  unverified_connection_methods: string[];
  default_connection_method?: string | null;
  parser_profile_code?: string | null;
  expected_file_formats: string[];
  filename_pattern?: string | null;
  instructions: string;
  live_adapter_implemented: boolean;
  connection_methods: FuelConnectionMethodDef[];
};

export type FuelSecretState = {
  configured: boolean;
  masked_display?: string | null;
};

export type FuelProviderConnection = {
  id: number;
  tenant_id: number;
  provider_code: string;
  connection_method: string;
  display_name?: string | null;
  account_reference?: string | null;
  enabled: boolean;
  auto_sync_enabled: boolean;
  sync_frequency?: string | null;
  config: Record<string, unknown>;
  secrets: Record<string, FuelSecretState>;
  last_sync_at?: string | null;
  last_sync_status?: string | null;
  last_sync_result?: string | null;
  last_tested_at?: string | null;
  last_test_status?: string | null;
  last_test_result?: string | null;
  created_at: string;
  updated_at: string;
};

export type FuelProviderConnectionWrite = {
  provider_code: string;
  connection_method: string;
  enabled?: boolean;
  auto_sync_enabled?: boolean;
  sync_frequency?: string | null;
  fields: Record<string, string>;
};

export type FuelAdapterAction = {
  success: boolean;
  attempted: boolean;
  result: string;
  provider_code: string;
  connection_method: string;
  message: string;
};

export async function listFuelProviders(): Promise<FuelProviderCatalog[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/providers`);
  return handle<FuelProviderCatalog[]>(res);
}

export async function getFuelProvider(providerCode: string): Promise<FuelProviderCatalog> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/providers/${encodeURIComponent(providerCode)}`);
  return handle<FuelProviderCatalog>(res);
}

export async function listFuelProviderConnections(): Promise<FuelProviderConnection[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/provider-connections`);
  return handle<FuelProviderConnection[]>(res);
}

export async function createFuelProviderConnection(
  payload: FuelProviderConnectionWrite,
): Promise<FuelProviderConnection> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/provider-connections`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<FuelProviderConnection>(res);
}

export async function updateFuelProviderConnection(
  id: number,
  payload: {
    connection_method?: string;
    enabled?: boolean;
    auto_sync_enabled?: boolean;
    sync_frequency?: string | null;
    fields?: Record<string, string>;
  },
): Promise<FuelProviderConnection> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/provider-connections/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<FuelProviderConnection>(res);
}

export async function testFuelProviderConnection(id: number): Promise<FuelAdapterAction> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/provider-connections/${id}/test`, {
    method: "POST",
  });
  return handle<FuelAdapterAction>(res);
}

export async function syncFuelProviderConnection(id: number): Promise<FuelAdapterAction> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/provider-connections/${id}/sync`, {
    method: "POST",
  });
  return handle<FuelAdapterAction>(res);
}

export type Driver = {
  id: number;
  /** The Person this roster row belongs to; assignment uses this id. */
  person_id?: number | null;
  first_name: string;
  last_name: string;
  phone?: string | null;
  email?: string | null;
  is_active: boolean;
  /** Present on list responses when tenant schema includes license fields. */
  license_expiry_date?: string | null;
};


// --- Fuel Segment 8: source review ---

export type FuelReviewQueueItem = {
  batch_id: number;
  tenant_id: number;
  provider_code: string;
  source_type: string;
  invoice_number?: string | null;
  invoice_date?: string | null;
  statement_start?: string | null;
  statement_end?: string | null;
  account_reference?: string | null;
  remote_filename?: string | null;
  source_storage_ref?: string | null;
  parser_rule_version?: string | null;
  provider_profile_code?: string | null;
  layout_status?: string | null;
  status: string;
  review_version: number;
  currencies: string[];
  transaction_count: number;
  control_count: number;
  pending_review_count: number;
  problem_count: number;
  layout_problems: string[];
  problem_summary: Record<string, unknown>;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  review_started_by?: string | null;
  review_started_at?: string | null;
  imported_at: string;
};

export type FuelReviewRow = {
  entity_type: "TRANSACTION" | "CONTROL" | string;
  entity_id: number;
  source_row_order?: number | null;
  review_status: string;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  parsed_row_role: string;
  reviewed_row_role?: string | null;
  effective_row_role: string;
  requires_review: boolean;
  review_reason?: string | null;
  warnings: string[];
  provider_raw: Record<string, unknown>;
  fields: Record<string, unknown>;
  editable_fields: string[];
};

export type FuelReviewWorkspace = {
  batch: FuelReviewQueueItem;
  rows: FuelReviewRow[];
  current_row: FuelReviewRow | null;
  progress: { total_rows: number; confirmed_rows: number; pending_rows: number };
  corrections: Array<Record<string, unknown>>;
  document: {
    source_storage_ref?: string | null;
    remote_filename?: string | null;
    source_type?: string | null;
    immutable: boolean;
    note?: string | null;
  };
  process_boundary: {
    action: string;
    reconciliation_implemented: boolean;
    finalization_implemented: boolean;
    message: string;
  };
};

export type FuelReviewCorrectionWrite = {
  field: string;
  reviewed_value: unknown;
  reason: string;
};

export type FuelDashboardStats = {
  needs_review_count: number;
  processed_last_7_days_count: number;
};

export async function getFuelDashboardStats(): Promise<FuelDashboardStats> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/dashboard/stats`);
  return handle<FuelDashboardStats>(res);
}

export async function listFuelReviewQueue(statuses?: string[]): Promise<FuelReviewQueueItem[]> {
  const qs =
    statuses && statuses.length
      ? `?${statuses.map((s) => `status=${encodeURIComponent(s)}`).join("&")}`
      : "";
  const res = await fetchWithTenant(`${API_BASE}/fuel/review/queue${qs}`);
  return handle<FuelReviewQueueItem[]>(res);
}

export async function getFuelReviewWorkspace(batchId: number): Promise<FuelReviewWorkspace> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/review/batches/${batchId}`);
  return handle<FuelReviewWorkspace>(res);
}

export function fuelReviewDocumentUrl(batchId: number): string {
  return `${API_BASE}/fuel/review/batches/${batchId}/document`;
}

export async function startFuelBatchReview(
  batchId: number,
  expectedVersion?: number | null,
): Promise<FuelReviewQueueItem> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/review/batches/${batchId}/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_version: expectedVersion ?? null }),
  });
  return handle<FuelReviewQueueItem>(res);
}

export async function confirmFuelReviewRow(
  batchId: number,
  entityType: string,
  entityId: number,
  payload: { expected_version?: number | null; corrections?: FuelReviewCorrectionWrite[] },
): Promise<{
  batch_id: number;
  review_version: number;
  confirmed: Record<string, unknown>;
  next_row: FuelReviewRow | null;
  progress: FuelReviewWorkspace["progress"];
  batch_status: string;
}> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/review/batches/${batchId}/rows/${encodeURIComponent(entityType)}/${entityId}/confirm`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        expected_version: payload.expected_version ?? null,
        corrections: payload.corrections ?? [],
      }),
    },
  );
  return handle(res);
}

export async function processFuelBatchReview(
  batchId: number,
  expectedVersion?: number | null,
): Promise<{
  batch_id: number;
  status: string;
  review_version: number;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  reconciliation_implemented: boolean;
  finalization_implemented: boolean;
  message: string;
}> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/review/batches/${batchId}/process`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_version: expectedVersion ?? null }),
  });
  return handle(res);
}

export type FuelBvdImportResult = {
  import_id: string;
  row_count: number;
  parse_status: string;
};

export type FuelBvdRow = {
  id: number;
  import_id: string;
  row_type: string;
  source_file_name?: string | null;
  source_file_sha256?: string | null;
  source_storage_ref?: string | null;
  source_page?: number | null;
  source_row_number?: number | null;
  parse_status?: string | null;
  parser_version?: string | null;
  extraction_warnings?: Record<string, unknown> | null;
  invoice_number?: string | null;
  invoice_date?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  due_date?: string | null;
  client_name?: string | null;
  client_address?: string | null;
  client_phone?: string | null;
  client_email?: string | null;
  card_number?: string | null;
  hst_number?: string | null;
  qst_number?: string | null;
  auth_code?: string | null;
  driver_name?: string | null;
  unit_number?: string | null;
  transaction_date?: string | null;
  site_number?: string | null;
  site_name?: string | null;
  site_city?: string | null;
  prov_st?: string | null;
  prod?: string | null;
  qty?: string | null;
  /** Canonical litres / gallons when known (processed Fuel grid). */
  quantity_unit?: string | null;
  retail?: string | null;
  billed?: string | null;
  pre_tax_amt?: string | null;
  hst?: string | null;
  gst?: string | null;
  pst?: string | null;
  qst?: string | null;
  disc_rate?: string | null;
  disc_amt?: string | null;
  final_amt?: string | null;
  cur?: string | null;
  currency_raw?: string | null;
  row_label?: string | null;
  product?: string | null;
  final_amount?: string | null;
  legend_code?: string | null;
  legend_product_name?: string | null;
  express_code?: string | null;
  express_tractor?: string | null;
  express_trailer?: string | null;
  express_cdl?: string | null;
  express_trip_number?: string | null;
  amount_cashed?: string | null;
  express_fee?: string | null;
  payee_raw?: string | null;
  notes_raw?: string | null;
  review_status?: string | null;
  reviewed_at?: string | null;
  reviewed_by?: string | null;
  field_corrections?: Record<
    string,
    {
      extracted_value: string;
      reviewed_value: string;
      reviewed_by?: string | null;
      reviewed_at?: string | null;
      correction_reason?: string | null;
    }
  > | null;
};

export type FuelBvdReviewSummary = {
  import_id: string;
  invoice_number: string;
  row_count: number;
  transaction_count: number;
  correction_count: number;
  review_status: string;
  final_amount?: string | null;
  currency?: string | null;
};

export type FuelBvdCorrectionInput = {
  fuel_bvd_id: number;
  field_name: string;
  reviewed_value: string;
  correction_reason?: string | null;
};

export async function saveFuelBvdReview(
  importId: string,
  corrections: FuelBvdCorrectionInput[],
): Promise<{ saved_corrections: number }> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/save-review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ corrections }),
  });
  return handle(res);
}

export async function getFuelBvdImportSummary(importId: string): Promise<FuelBvdReviewSummary> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/summary`);
  return handle(res);
}

export type FuelBvdSourceReconciliation = {
  passed: boolean;
  transaction_total: string;
  all_unit_total: string;
  provider_grand_total: string | null;
  difference: string;
  checks: Array<{
    code: string;
    status: string;
    expected?: string | null;
    actual?: string | null;
    difference?: string | null;
    detail?: string | null;
  }>;
  currencies_seen?: string[];
};

export async function getFuelBvdSourceReconciliation(
  importId: string,
): Promise<FuelBvdSourceReconciliation> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/source-reconciliation`,
  );
  return handle(res);
}

export async function processFuelBvdImport(importId: string): Promise<FuelBvdReviewSummary> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/process`, {
    method: "POST",
  });
  return handle(res);
}

export type FuelBvdUploadErrorDisplay = {
  title: string;
  message: string;
  duplicateImportId?: string;
};

/** Turn FastAPI fuel BVD upload errors into operator-facing title + message (not raw JSON). */
export function getFuelBvdUploadErrorDisplay(err: unknown): FuelBvdUploadErrorDisplay {
  const fallback: FuelBvdUploadErrorDisplay = {
    title: "Upload failed",
    message: "Use a digital BVD fuel card statement PDF.",
  };
  if (!(err instanceof Error) || !err.message.trim()) {
    return fallback;
  }
  const raw = err.message.trim();
  if (!raw.startsWith("{")) {
    if (raw.length <= 300) {
      return { title: "Upload failed", message: raw };
    }
    return fallback;
  }
  try {
    const body = JSON.parse(raw) as { detail?: unknown };
    const d = body.detail;
    if (typeof d === "string") {
      if (d === "Internal server error") {
        return {
          title: "Upload failed",
          message:
            "Something went wrong on the server while processing the PDF. Try again; if it persists, contact support.",
        };
      }
      return { title: "Upload failed", message: d };
    }
    if (d && typeof d === "object" && !Array.isArray(d)) {
      const rec = d as Record<string, unknown>;
      const code = typeof rec.code === "string" ? rec.code : "";
      const detail = typeof rec.detail === "string" ? rec.detail : "";
      if (
        code === "LAYOUT_UNRECOGNIZED" ||
        code === "PROVIDER_LAYOUT_UNRECOGNIZED" ||
        detail.includes("PROVIDER_LAYOUT_UNRECOGNIZED")
      ) {
        return {
          title: "PDF not recognized",
          message:
            "This doesn't match a standard BVD fuel card statement.\nUpload a BVD invoice PDF.",
        };
      }
      if (code === "NOT_PDF") {
        return {
          title: "Invalid file",
          message: detail || "Upload must be a PDF file.",
        };
      }
      if (
        code === "FUEL_DUPLICATE_EXACT" ||
        code === "FUEL_DUPLICATE_DOCUMENT" ||
        code === "FUEL_POSSIBLE_REVISION" ||
        code === "FUEL_DUPLICATE_TRANSACTIONS"
      ) {
        const invoice = typeof rec.invoice_number === "string" ? rec.invoice_number : undefined;
        const invDate = typeof rec.invoice_date === "string" ? rec.invoice_date.slice(0, 10) : undefined;
        const start = typeof rec.start_date === "string" ? rec.start_date.slice(0, 10) : undefined;
        const end = typeof rec.end_date === "string" ? rec.end_date.slice(0, 10) : undefined;
        const status = typeof rec.existing_status === "string" ? rec.existing_status : "PENDING";
        const period =
          start && end ? `Charge period: ${start} – ${end}` : start ? `Charge period starts: ${start}` : "";
        const lines = [
          invoice ? `BVD Invoice ${invoice}` : "BVD invoice",
          invDate ? `Invoice date: ${invDate}` : "",
          period,
          `Status: ${status === "SOURCE_REVIEWED" ? "Completed" : status === "IN_REVIEW" ? "In review" : "Pending"}`,
        ].filter(Boolean);
        return {
          title: "Invoice already uploaded",
          message: lines.join("\n"),
          duplicateImportId:
            typeof rec.existing_import_id === "string" ? rec.existing_import_id : undefined,
        };
      }
      if (detail) return { title: "Upload rejected", message: detail };
      if (code) return { title: "Upload rejected", message: code };
    }
  } catch {
    /* fall through */
  }
  return fallback;
}

/** @deprecated Prefer getFuelBvdUploadErrorDisplay for UI */
export function formatFuelBvdUploadError(err: unknown): string {
  const { title, message } = getFuelBvdUploadErrorDisplay(err);
  return `${title}: ${message}`;
}

export type FuelBvdImportListItem = {
  import_id: string;
  invoice_number: string;
  review_status: string;
  uploaded_at?: string | null;
  source_file_name?: string | null;
};

export type FuelBvdCompletedBasicLine = {
  key: string;
  label: string;
  amount: string;
};

export type FuelBvdCompletedBasic = {
  provider: string;
  import_id: string;
  invoice_number: string;
  review_status: string;
  read_only: boolean;
  processed_at?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  card_number?: string | null;
  purchase_card_count?: number;
  purchase_card_numbers?: string[];
  due_date?: string | null;
  invoice_disc_amt?: string;
  unit_count: number;
  unit_numbers: string[];
  total_amount: string;
  currency?: string | null;
  categories: FuelBvdCompletedBasicLine[];
  taxes: FuelBvdCompletedBasicLine[];
  account_code?: string | null;
  usd_transaction_total?: string | null;
  cad_transaction_total?: string | null;
  usd_provider_control?: string | null;
  transaction_count?: number | null;
  control_count?: number | null;
};

export async function listFuelBvdImports(options?: {
  reviewStatus?: string;
  excludeReviewStatus?: string;
}): Promise<FuelBvdImportListItem[]> {
  const params = new URLSearchParams();
  if (options?.reviewStatus) params.set("review_status", options.reviewStatus);
  if (options?.excludeReviewStatus) params.set("exclude_review_status", options.excludeReviewStatus);
  const qs = params.toString();
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/imports${qs ? `?${qs}` : ""}`);
  return handle(res);
}

export type FuelProcessedCurrencyTotal = {
  currency: string;
  amount: string;
};

export type FuelProcessedCurrencyFinancial = {
  currency: string;
  total_amount: string;
  /** Null when discount is not known for all lines in this currency bucket. */
  discount_amount: string | null;
};

export type FuelProcessedSummary = {
  batch_id: number;
  provider_code: string;
  source_import_ref: string | null;
  source_storage_ref: string | null;
  account_reference: string | null;
  invoice_number: string;
  period_start: string | null;
  period_end: string | null;
  due_date: string | null;
  finalized_at: string | null;
  batch_status: string;
  transaction_count: number;
  control_count: number;
  currency_totals: FuelProcessedCurrencyTotal[];
  currency_financial_summaries: FuelProcessedCurrencyFinancial[];
  provider_control_totals: FuelProcessedCurrencyTotal[];
  cad_transaction_total: string | null;
  usd_transaction_total: string | null;
  usd_provider_control: string | null;
  purchase_card_count: number;
  purchase_card_numbers: string[];
  total_amount: string;
  currency: string | null;
  read_only: boolean;
  review_status: string;
};

export type FuelProcessedDetail = FuelProcessedSummary & {
  canonical_transactions: FuelCanonicalTransaction[];
  operational_transactions: FuelProcessedOperationalTransaction[];
};

export async function listFuelProcessed(options?: {
  provider_code?: string;
  limit?: number;
}): Promise<FuelProcessedSummary[]> {
  const params = new URLSearchParams();
  if (options?.provider_code) params.set("provider_code", options.provider_code);
  if (options?.limit != null) params.set("limit", String(options.limit));
  const qs = params.toString();
  const res = await fetchWithTenant(`${API_BASE}/fuel/processed${qs ? `?${qs}` : ""}`);
  return handle(res);
}

export async function getFuelProcessedBatch(batchId: number): Promise<FuelProcessedDetail> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/processed/${batchId}`);
  return handle(res);
}

export async function listFuelBvdCompletedHistory(): Promise<FuelBvdCompletedBasic[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/history`);
  return handle(res);
}

export async function listFuelNationwideCompletedHistory(): Promise<FuelBvdCompletedBasic[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/nationwide/history`);
  return handle(res);
}

export async function getFuelBvdCompletedBasic(importId: string): Promise<FuelBvdCompletedBasic> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/completed-basic`,
  );
  return handle(res);
}

export async function discardFuelBvdStage(importId: string): Promise<{ discarded: boolean }> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/discard`,
    { method: "POST" },
  );
  return handle(res);
}

export async function uploadFuelBvdPdf(file: File): Promise<FuelBvdImportResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/imports`, {
    method: "POST",
    body: form,
  });
  return handle(res);
}

export async function getFuelBvdImportRows(importId: string): Promise<FuelBvdRow[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/rows`);
  return handle(res);
}

export function fuelBvdDocumentUrl(importId: string): string {
  return `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/document`;
}

export type FuelNationwideImportResult = {
  import_id: string;
  row_count: number;
  parse_status: string;
};

export type FuelNationwideRow = {
  currency_raw?: string | null;
  quantity_unit?: string | null;
  id: number;
  import_id: string;
  row_type: string;
  source_page?: number | null;
  source_row_number?: number | null;
  review_status?: string | null;
  account_code?: string | null;
  invoice_number?: string | null;
  invoice_start_date?: string | null;
  invoice_end_date?: string | null;
  due_date?: string | null;
  customer_name?: string | null;
  card_number?: string | null;
  unit_number?: string | null;
  transaction_date?: string | null;
  city?: string | null;
  prov_st?: string | null;
  product?: string | null;
  volume?: string | null;
  ex_gst_per_unit?: string | null;
  total?: string | null;
  network?: string | null;
  currency?: string | null;
  usa_discount?: string | null;
  missed_disc?: string | null;
  oon_fees?: string | null;
  control_type?: string | null;
  row_label?: string | null;
  control_line_raw?: string | null;
  declared_amount?: string | null;
  gst?: string | null;
  pst?: string | null;
  qst?: string | null;
  field_corrections?: Record<string, { reviewed_value: string; extracted_value: string }>;
};

export type FuelNationwideSourceReconciliation = {
  passed: boolean;
  checks: Array<{ code: string; status: string; message?: string; expected?: string; actual?: string }>;
  usd_row_total_sum?: string | null;
  usd_precision_extension?: string | null;
  usd_provider_control?: string | null;
  usd_precision_difference?: string | null;
  cad_ex_tax_control?: string | null;
  cad_gst?: string | null;
  cad_pst?: string | null;
  cad_subtotal?: string | null;
};

export type FuelNationwideReviewSummary = {
  import_id: string;
  invoice_number?: string | null;
  row_count: number;
  transaction_count: number;
  correction_count: number;
  review_status: string;
  account_code?: string | null;
};

export async function uploadFuelNationwidePdf(file: File): Promise<FuelNationwideImportResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/fuel/nationwide/imports`, { method: "POST", body: form });
  return handle(res);
}

export async function getFuelNationwideImportRows(importId: string): Promise<FuelNationwideRow[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/rows`);
  return handle(res);
}

export async function getFuelNationwideSourceReconciliation(
  importId: string,
): Promise<FuelNationwideSourceReconciliation> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/source-reconciliation`,
  );
  return handle(res);
}

export async function getFuelNationwideImportSummary(importId: string): Promise<FuelNationwideReviewSummary> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/summary`);
  return handle(res);
}

export async function saveFuelNationwideReview(
  importId: string,
  corrections: { fuel_nationwide_id: number; field_name: string; reviewed_value: string }[],
): Promise<{ saved_corrections: number }> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/save-review`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ corrections }),
    },
  );
  return handle(res);
}

export async function processFuelNationwideImport(importId: string): Promise<FuelNationwideReviewSummary> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/process`, {
    method: "POST",
  });
  return handle(res);
}

export async function discardFuelNationwideStage(importId: string): Promise<{ discarded: boolean }> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/discard`,
    { method: "POST" },
  );
  return handle(res);
}

export function fuelNationwideDocumentUrl(importId: string): string {
  return `${API_BASE}/fuel/nationwide/imports/${encodeURIComponent(importId)}/document`;
}

export function getFuelNationwideUploadErrorDisplay(err: unknown): FuelBvdUploadErrorDisplay {
  return getFuelBvdUploadErrorDisplay(err);
}

export type FuelChargeCategory = {
  code: string;
  display_name: string;
  description?: string | null;
  active: boolean;
};

export type FuelClassificationSummary = {
  import_id: string;
  confirmed: number;
  needs_review: number;
  total: number;
};

export type FuelUnresolvedReasonGroup = {
  provider_code: string;
  provider_section_raw: string;
  provider_reason_raw: string;
  normalized_reason_key: string;
  transaction_count: number;
  totals: { currency: string | null; amount: string }[];
  transaction_ids: number[];
  classification?: string | null;
};

export type FuelClassificationAuditEvent = {
  id: number;
  fuel_transaction_id: number;
  provider_reason_raw?: string | null;
  previous_category?: string | null;
  proposed_category: string;
  source?: string | null;
  mapping_id?: number | null;
  actor_user_id?: string | null;
  created_at?: string | null;
  remember_mapping?: boolean | null;
  apply_matching_in_import?: boolean | null;
};

export type FuelCanonicalTransaction = {
  id: number;
  batch_id: number;
  source_row_id?: string | null;
  source_vendor?: string | null;
  provider_section_raw?: string | null;
  provider_transaction_identity?: string | null;
  provider_reason_raw?: string | null;
  product_code_raw?: string | null;
  principal_amount?: string | null;
  provider_fee_amount?: string | null;
  unit_price?: string | null;
  billed_amount?: string | null;
  retail_amount?: string | null;
  provider_discount_amount?: string | null;
  total_amount?: string | null;
  currency?: string | null;
  currency_raw?: string | null;
  classification?: string | null;
  classification_status?: string | null;
  classification_source?: string | null;
};

/** Checkpoint 1: provider-neutral TruckERP processed-Fuel workspace row (fuel_transactions only). */
export type FuelProcessedOperationalTransaction = {
  id: number;
  batch_id: number;
  source_row_order: number;
  source_row_id: string | null;
  source_vendor: string;
  transaction_date: string | null;
  transaction_datetime_source: string;
  transaction_timezone_source: string | null;
  unit_number_snapshot: string | null;
  card_or_account_id: string | null;
  driver_name_snapshot: string | null;
  person_id: number | null;
  truck_id: number | null;
  owner_operator_payee_id: number | null;
  city: string | null;
  province_state: string | null;
  country: string | null;
  merchant_site: string | null;
  site_number: string | null;
  site_name: string | null;
  provider_transaction_identity: string | null;
  provider_reference_raw: string | null;
  provider_raw: Record<string, unknown>;
  product: string | null;
  product_code_raw: string | null;
  quantity: string | null;
  quantity_unit: string | null;
  unit_price: string | null;
  retail_amount: string | null;
  pre_tax_amount: string | null;
  provider_discount_amount: string | null;
  gst_amount: string | null;
  hst_amount: string | null;
  pst_amount: string | null;
  qst_amount: string | null;
  total_amount: string | null;
  currency: string | null;
  principal_amount: string | null;
  provider_fee_amount: string | null;
  classification: string | null;
  classification_status: string | null;
  financial_responsibility: string | null;
  owner_operator_charge_amount: string | null;
  settlement_deduction_candidate: boolean | null;
  settlement_deduction_basis_amount: string | null;
};

export function fuelReviewBatchDocumentUrl(batchId: number): string {
  return `${API_BASE}/fuel/review/batches/${batchId}/document`;
}

export async function getFuelChargeCategories(): Promise<FuelChargeCategory[]> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/charge-categories`);
  return handle(res);
}

export async function getFuelBvdCanonicalTransactions(
  importId: string,
): Promise<FuelCanonicalTransaction[]> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/canonical-transactions`,
  );
  return handle(res);
}

export async function getFuelBvdClassificationSummary(importId: string): Promise<FuelClassificationSummary> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/classification-summary`,
  );
  return handle(res);
}

export async function getFuelBvdUnresolvedClassificationGroups(
  importId: string,
): Promise<FuelUnresolvedReasonGroup[]> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/classification-unresolved-groups`,
  );
  return handle(res);
}

export async function getFuelBvdClassificationAudit(importId: string): Promise<FuelClassificationAuditEvent[]> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/classification-audit`,
  );
  return handle(res);
}

export async function classifyFuelReasonGroup(
  importId: string,
  body: {
    provider_section_raw: string;
    provider_reason_raw: string;
    canonical_category: string;
    remember_mapping: boolean;
  },
): Promise<FuelCanonicalTransaction[]> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/bvd/imports/${encodeURIComponent(importId)}/classification-reason-group`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return handle(res);
}

export async function setFuelTransactionClassification(
  transactionId: number,
  body: {
    canonical_category: string;
    remember_mapping: boolean;
    apply_matching_in_import?: boolean;
  },
): Promise<FuelCanonicalTransaction> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/transactions/${transactionId}/classification`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle(res);
}

export type FuelManualEntryStage = {
  stage_id: string;
  provider_code: string;
  status: string;
  entry_method: "DIRECT" | "RECEIPT";
  draft: Record<string, unknown>;
  extraction_raw?: Record<string, unknown> | null;
  validation_snapshot?: Record<string, unknown> | null;
  requires_review: boolean;
  source_file_name?: string | null;
  has_receipt_attachment: boolean;
  processed_batch_id?: number | null;
  expires_at?: string | null;
};

export type FuelManualEntryValidateResult = {
  ok: boolean;
  requires_review: boolean;
  review_reasons: string[];
  derived_fields: Record<string, string>;
};

export type FuelManualEntryProcessResult = {
  batch_id: number;
  transaction_id: number;
  provider_code: string;
  status: string;
  parser_version?: string | null;
};

export async function createFuelManualEntryStage(): Promise<FuelManualEntryStage> {
  const res = await fetchWithTenant(`${API_BASE}/fuel/manual-entry/stages`, { method: "POST" });
  return handle(res);
}

export async function uploadFuelManualEntryReceipt(
  file: File,
  extractionJson?: string,
): Promise<FuelManualEntryStage> {
  const form = new FormData();
  form.append("file", file);
  if (extractionJson?.trim()) {
    form.append("extraction_json", extractionJson);
  }
  const res = await fetchWithTenant(`${API_BASE}/fuel/manual-entry/stages/receipt`, {
    method: "POST",
    body: form,
  });
  return handle(res);
}

export async function getFuelManualEntryStage(stageId: string): Promise<FuelManualEntryStage> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/manual-entry/stages/${encodeURIComponent(stageId)}`,
  );
  return handle(res);
}

export async function patchFuelManualEntryStage(
  stageId: string,
  draft: Record<string, unknown>,
): Promise<FuelManualEntryStage> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/manual-entry/stages/${encodeURIComponent(stageId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ draft }),
    },
  );
  return handle(res);
}

export async function validateFuelManualEntryStage(
  stageId: string,
): Promise<FuelManualEntryValidateResult> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/manual-entry/stages/${encodeURIComponent(stageId)}/validate`,
    { method: "POST" },
  );
  return handle(res);
}

export async function processFuelManualEntryStage(
  stageId: string,
): Promise<FuelManualEntryProcessResult> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/manual-entry/stages/${encodeURIComponent(stageId)}/process`,
    { method: "POST" },
  );
  return handle(res);
}

export async function discardFuelManualEntryStage(stageId: string): Promise<{ ok: boolean }> {
  const res = await fetchWithTenant(
    `${API_BASE}/fuel/manual-entry/stages/${encodeURIComponent(stageId)}/discard`,
    { method: "POST" },
  );
  return handle(res);
}

export type TollFileBatchListItem = {
  batch_id: number;
  source_type: string;
  file_format: string | null;
  filename: string | null;
  source_hash: string | null;
  status: string;
  row_count: number;
  imported_at: string | null;
  csv_column_keys?: string[];
  csv_raw_header_names?: string[];
};

export type TollFileSourceRow = {
  source_row_order: number;
  source_line_number?: number | null;
  cells: Record<string, string>;
  values: string[];
};

export type TollFileBatchDetail = TollFileBatchListItem & {
  headers: string[];
  rows: TollFileSourceRow[];
  total_row_count: number;
  row_offset: number;
  row_limit: number;
};

export type TollCsvIntakeResult = {
  batch_id: number;
  source_type: string;
  file_format: string;
  filename: string;
  source_hash: string;
  row_count: number;
  headers: string[];
  csv_raw_header_names?: string[];
  csv_column_keys?: string[];
  duplicate_match_count: number;
  duplicate_batch_ids: number[];
  status: string;
  preview_rows: Record<string, string>[];
};

export async function listTollFileBatches(q?: string): Promise<TollFileBatchListItem[]> {
  const url = new URL(`${API_BASE}/tolls/files`, window.location.origin);
  if (q?.trim()) url.searchParams.set("q", q.trim());
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle(res);
}

export async function getTollFileBatch(
  batchId: number,
  opts?: { rowOffset?: number; rowLimit?: number },
): Promise<TollFileBatchDetail> {
  const url = new URL(`${API_BASE}/tolls/files/${batchId}`, window.location.origin);
  if (opts?.rowOffset != null) url.searchParams.set("row_offset", String(opts.rowOffset));
  if (opts?.rowLimit != null) url.searchParams.set("row_limit", String(opts.rowLimit));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle(res);
}

export async function uploadTollCsvFile(file: File): Promise<TollCsvIntakeResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/tolls/files/csv`, {
    method: "POST",
    body: form,
  });
  return handle(res);
}

export type TollPdfReviewListItem = {
  batch_id: number;
  source_type: string;
  file_format: string | null;
  profile_code: string;
  filename: string | null;
  source_hash: string | null;
  status: string;
  review_status: string;
  imported_at: string | null;
  statement_date: string | null;
  account_number: string | null;
  period_start: string | null;
  period_end: string | null;
  source_total_trip_count: number | null;
  source_total_trip_charge: string | null;
  parsed_trip_count: number;
  parsed_total_trip_charge: string | null;
  trip_count_matches: boolean;
  trip_total_matches: boolean;
  reconciliation_ok: boolean;
};

export type TollPdfReviewRow = {
  row_id?: number;
  source_row_order: number;
  source_page_number?: number | null;
  post_date?: string | null;
  entry_date?: string | null;
  entry_time?: string | null;
  exit_date?: string | null;
  exit_time?: string | null;
  agency_raw?: string | null;
  entry_location?: string | null;
  entry_lane?: string | null;
  exit_location?: string | null;
  exit_lane?: string | null;
  transponder_number?: string | null;
  plate_number?: string | null;
  trip_charge: string;
  trip_charge_raw?: string | null;
  source_group_transponder?: string | null;
  source_group_plate?: string | null;
  provider_raw?: Record<string, unknown>;
  effective?: Record<string, unknown>;
  changed_fields?: string[];
};

export type TollPdfReviewDetail = TollPdfReviewListItem & {
  start_balance?: string | null;
  end_balance?: string | null;
  total_payment_amount?: string | null;
  total_payment_count?: number | null;
  source_page_count?: number | null;
  source_metadata?: Record<string, unknown>;
  total_row_count: number;
  row_offset: number;
  row_limit: number;
  rows: TollPdfReviewRow[];
  effective_trip_count?: number | null;
  effective_total_trip_charge?: string | null;
  effective_reconciliation_ok?: boolean | null;
};

export type TollPdfRowCorrection = {
  row_id: number;
  batch_id: number;
  reconciliation_ok: boolean;
  effective_trip_count: number;
  effective_total_trip_charge: string;
  review_status: string;
};

export type TollPdfRowCorrectionPatch = {
  post_date?: string | null;
  entry_date?: string | null;
  entry_time?: string | null;
  exit_date?: string | null;
  exit_time?: string | null;
  agency_raw?: string | null;
  entry_location?: string | null;
  entry_lane?: string | null;
  exit_location?: string | null;
  exit_lane?: string | null;
  transponder_number?: string | null;
  plate_number?: string | null;
  trip_charge?: string | null;
  reason?: string | null;
};

export type TollProcessResult = {
  source_id: string;
  processed_transaction_count: number;
  processed_totals: { currency: string | null; amount: string }[];
  reconciliation: Record<string, unknown>;
  process_status: string;
  idempotent_replay?: boolean;
};

export type TollPdfIntakeResult = {
  batch_id: number;
  source_type: string;
  file_format: string;
  profile_code: string;
  filename: string;
  source_hash: string;
  status: string;
  review_status: string;
  duplicate_match_count: number;
  duplicate_batch_ids: number[];
  statement_date?: string | null;
  account_number?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  source_total_trip_count?: number | null;
  source_total_trip_charge?: string | null;
  parsed_trip_count: number;
  parsed_total_trip_charge: string;
  trip_count_matches: boolean;
  trip_total_matches: boolean;
  reconciliation_ok: boolean;
};

export async function listTollPdfReviews(q?: string): Promise<TollPdfReviewListItem[]> {
  const url = new URL(`${API_BASE}/tolls/pdf-reviews`, window.location.origin);
  if (q?.trim()) url.searchParams.set("q", q.trim());
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle(res);
}

export async function getTollPdfReview(
  batchId: number,
  opts?: { rowOffset?: number; rowLimit?: number },
): Promise<TollPdfReviewDetail> {
  const url = new URL(`${API_BASE}/tolls/pdf-reviews/${batchId}`, window.location.origin);
  if (opts?.rowOffset != null) url.searchParams.set("row_offset", String(opts.rowOffset));
  if (opts?.rowLimit != null) url.searchParams.set("row_limit", String(opts.rowLimit));
  const res = await fetchWithTenant(url.toString().replace(window.location.origin, ""));
  return handle(res);
}

export const TOLL_PDF_PROFILE_EZPASS_WVPA_MONTHLY = "EZPASS_WVPA_MONTHLY_STATEMENT_PDF";

export async function patchTollPdfReviewRow(
  batchId: number,
  rowId: number,
  payload: TollPdfRowCorrectionPatch,
): Promise<TollPdfRowCorrection> {
  const res = await fetchWithTenant(
    `${API_BASE}/tolls/pdf-reviews/${encodeURIComponent(batchId)}/rows/${encodeURIComponent(rowId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return handle(res);
}

export async function processTollPdfReview(batchId: number): Promise<TollProcessResult> {
  const res = await fetchWithTenant(
    `${API_BASE}/tolls/pdf-reviews/${encodeURIComponent(batchId)}/process`,
    { method: "POST" },
  );
  return handle(res);
}

export type TollUploadProvider = string;

export type TollProviderCatalog = {
  provider_code: string;
  provider_name: string;
  issuer_authority: string | null;
  home_state: string | null;
  statement_format: string | null;
  supports_pdf: boolean;
  supports_csv: boolean;
  supports_api: boolean;
  accepted_networks: string[];
  transaction_state: string | null;
  facility_authority: string | null;
  catalog_kind: string;
  intake_status: string;
  upload_choice: boolean;
};

export async function listTollProviders(): Promise<TollProviderCatalog[]> {
  const res = await fetchWithTenant(`${API_BASE}/tolls/providers`);
  return handle(res);
}

export async function uploadTollFile(
  file: File,
  providerCode: TollUploadProvider,
): Promise<TollPdfIntakeResult> {
  const form = new FormData();
  form.append("file", file);
  form.append("provider_code", providerCode);
  const res = await fetchWithTenant(`${API_BASE}/tolls/files/upload`, {
    method: "POST",
    body: form,
  });
  return handle(res);
}

export async function uploadTollPdfFile(
  file: File,
  profileCode: string,
): Promise<TollPdfIntakeResult> {
  const form = new FormData();
  form.append("file", file);
  form.append("profile_code", profileCode);
  const res = await fetchWithTenant(`${API_BASE}/tolls/files/pdf`, {
    method: "POST",
    body: form,
  });
  return handle(res);
}

export type TollManualStage = {
  stage_id: number;
  source_type: string;
  file_format: string | null;
  status: string;
  post_date?: string | null;
  event_date?: string | null;
  event_time?: string | null;
  agency_raw?: string | null;
  entry_location?: string | null;
  entry_lane?: string | null;
  exit_location?: string | null;
  exit_lane?: string | null;
  transponder_number?: string | null;
  plate_number?: string | null;
  plate_state?: string | null;
  trip_charge?: string | null;
  currency?: string | null;
  notes?: string | null;
  unresolved_vehicle_identity: boolean;
  vehicle_identity_status?: string | null;
  source_evidence_json?: Record<string, unknown>;
};

export type TollManualStagePatch = {
  post_date?: string | null;
  event_date?: string | null;
  event_time?: string | null;
  agency_raw?: string | null;
  entry_location?: string | null;
  entry_lane?: string | null;
  exit_location?: string | null;
  exit_lane?: string | null;
  transponder_number?: string | null;
  plate_number?: string | null;
  plate_state?: string | null;
  trip_charge?: string | null;
  notes?: string | null;
  unresolved_vehicle_identity?: boolean;
};

export type TollManualValidateResult = {
  ok: boolean;
  errors: { code: string; message: string }[];
  stage: TollManualStage;
};

export async function listTollManualStages(): Promise<TollManualStage[]> {
  const res = await fetchWithTenant(`${API_BASE}/tolls/manual-entry/stages`);
  return handle(res);
}

export async function createTollManualStage(payload?: TollManualStagePatch): Promise<TollManualStage> {
  const res = await fetchWithTenant(`${API_BASE}/tolls/manual-entry/stages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload ?? {}),
  });
  return handle(res);
}

export async function getTollManualStage(stageId: number): Promise<TollManualStage> {
  const res = await fetchWithTenant(`${API_BASE}/tolls/manual-entry/stages/${encodeURIComponent(stageId)}`);
  return handle(res);
}

export async function patchTollManualStage(
  stageId: number,
  payload: TollManualStagePatch,
): Promise<TollManualStage> {
  const res = await fetchWithTenant(`${API_BASE}/tolls/manual-entry/stages/${encodeURIComponent(stageId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle(res);
}

export async function validateTollManualStage(stageId: number): Promise<TollManualValidateResult> {
  const res = await fetchWithTenant(
    `${API_BASE}/tolls/manual-entry/stages/${encodeURIComponent(stageId)}/validate`,
    { method: "POST" },
  );
  return handle(res);
}

export async function discardTollManualStage(stageId: number): Promise<{ ok: boolean }> {
  const res = await fetchWithTenant(
    `${API_BASE}/tolls/manual-entry/stages/${encodeURIComponent(stageId)}/discard`,
    { method: "POST" },
  );
  return handle(res);
}

export async function processTollManualStage(stageId: number): Promise<TollProcessResult> {
  const res = await fetchWithTenant(
    `${API_BASE}/tolls/manual-entry/stages/${encodeURIComponent(stageId)}/process`,
    { method: "POST" },
  );
  return handle(res);
}

export type DeductionLine = {
  key: "park" | "insurance" | "plates" | "eld" | "ifta" | "tolls" | "fuel";
  payer?: "company" | "oo" | null;
  amount?: string | null;
  per?: "per month" | "per quarter" | "per year" | null;
  due_date?: string | null;
  due_day?: number | null;
  mode?: "once" | "split" | null;
};

export type HiringTerms = {
  pay_type: "payroll" | "inc" | "oo" | null;
  method: "mile" | "hour" | "salary" | "comm" | null;
  corporation_legal_name?: string | null;
  business_number?: string | null;
  hst_number?: string | null;
  driving_kind?: "long_haul" | "city_local" | "shunt_yard" | null;
  licence_class?: string | null;
  probation_days?: 30 | 60 | 90 | null;
  team?: "no" | "primary" | "co_driver" | null;
  own_trailer?: "no" | "yes" | null;
  currency?: "CAD" | "USD" | null;
  rate_per_mile: string | null; empty_miles: "paid" | "no" | null; empty_rate: string | null;
  hourly_rate: string | null; salary: string | null; commission_pct: string | null;
  detention_rate: string | null; stop_pay: string | null;
  hire_date: string | null; start_date: string | null;
  frequency: "WEEKLY" | "BIWEEKLY" | "SEMI_MONTHLY" | "MONTHLY" | null;
  payday: number | null; payday_first: string | null; payday_second: string | null; hold_weeks: number;
  overtime: string | null; province: string | null; vacation_pct: string | null; vacation_weeks: string | null;
  vacation_method: string | null; cpp: string; ei: string;
  escrow: "no" | "yes" | null; escrow_total: string | null; escrow_amount: string | null;
  escrow_per: "per month" | "per quarter" | "per year" | null;
  deductions: DeductionLine[];
  fuel_option: "retail" | "full" | "fixed" | "pct" | null; fuel_value: string | null; fuel_unit: string | null;
};

export type OfferSummary = {
  number: string;
  version: number;
  status: "sent" | "accepted" | "declined" | "withdrawn" | "expired" | "superseded";
  sent_to: string | null;
  sent_at: string | null;
  expires_on: string | null;
  email_status: "pending" | "sent" | "failed";
  signer_name: string | null;
  signed_at: string | null;
  declined_reason: string | null;
  declined_by?: string | null;
  declined_at?: string | null;
};

export type HiringState = {
  stage: number;
  offer?: OfferSummary | null;
  approve_blocked?: string | null;
  terms: HiringTerms;
  applicant_pick: "payroll" | "inc" | "oo" | null;
  role: string | null;
  corporation: { corporation_legal_name: string | null; business_number: string | null; hst_number: string | null };
  applicant_name: string;
  missing: string[];
};

/** The server's refusal as a sentence a person can read, never the raw JSON. */
function hiringErrorText(body: string): string {
  try {
    const detail = JSON.parse(body).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      if (detail.some((d) => d.type === "extra_forbidden")) return "This page is out of date. Refresh it and try again.";
      const fields = detail.map((d) => String(d.loc?.[d.loc.length - 1] ?? "a field").replace(/_/g, " "));
      return `Check what you entered in: ${[...new Set(fields)].join(", ")}.`;
    }
    if (typeof detail?.message === "string") return detail.message;
  } catch { /* not JSON */ }
  return "Something went wrong. Refresh the page and try again.";
}

async function hiringCall(id: number, path: string, init?: RequestInit): Promise<HiringState> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}/${path}`, init);
  if (!res.ok) throw new Error(hiringErrorText(await res.text()));
  return res.json();
}
export const getHiringState = (id: number) => hiringCall(id, "hiring-terms");
export const saveHiringTerms = (id: number, terms: HiringTerms) =>
  hiringCall(id, "hiring-terms", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(terms) });
export const sendOffer = (id: number) => hiringCall(id, "offer", { method: "POST" });
export const resendOffer = (id: number) => hiringCall(id, "offer/resend", { method: "POST" });
export const withdrawOffer = (id: number) => hiringCall(id, "offer/withdraw", { method: "POST" });
export async function offerPdfUrl(id: number): Promise<string> {
  const res = await fetchWithTenant(`${API_BASE}/application-onboarding/applications/${id}/offer/pdf`);
  if (!res.ok) throw new Error(await res.text());
  return URL.createObjectURL(await res.blob());
}

export type ApplicantOffer = {
  status: "sent" | "accepted" | "declined";
  company: string;
  name: string;
  expires_on: string;
  consent_text: string;
};
const applicantOfferUrl = (path: string, token: string) =>
  `${API_BASE}/application-onboarding/applicant/offer${path}?token=${encodeURIComponent(token)}`;
export const applicantOfferPdfUrl = (token: string) => applicantOfferUrl("/pdf", token);
export async function getApplicantOffer(token: string) {
  return handle<ApplicantOffer>(await fetchWithTenant(applicantOfferUrl("", token)));
}
export async function answerApplicantOffer(token: string, action: "sign" | "decline", body: object) {
  const res = await fetchWithTenant(applicantOfferUrl(`/${action}`, token), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handle<{ status: string }>(res);
}

export const recommendApplication = (id: number) => hiringCall(id, "recommend", { method: "POST" });
export const approveApplicationAsDraft = (id: number) => hiringCall(id, "approve-application", { method: "POST" });


// ---- Driving licence (People): derived authorization, parser read, renewal, temporary licence -------------------------
export type DrivingAuthorization = {
  status: "valid" | "valid_temporary" | "expired" | "missing" | "incomplete";
  authorized: boolean;
  source: "permanent" | "temporary" | null;
  valid_until: string | null;
  reason: string | null;
  problems: string[];
  policy_not_enforced: string[];
};

export async function getDrivingAuthorization(personId: number): Promise<DrivingAuthorization> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/driving-authorization`);
  return handle<DrivingAuthorization>(res);
}

export type LicenceReadResult = {
  session: string;
  fields: Record<string, string>;
  extract_status: string;
  /** Informational notes from the licence barcode parser; never blocking. */
  warnings?: { code?: string; message?: string; field?: string }[];
  staged_front_token: string | null;
  staged_back_token: string | null;
};

/** Step 1 of a replacement: upload the new licence image(s); the existing DL parser reads the back. Saves nothing. */
export async function readPersonLicenceImages(
  personId: number,
  files: { back?: File | null; front?: File | null },
): Promise<LicenceReadResult> {
  const form = new FormData();
  if (files.back) form.append("back", files.back);
  if (files.front) form.append("front", files.front);
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/licence/renewal/read`, { method: "POST", body: form });
  return handle<LicenceReadResult>(res);
}

export type LicenceRenewalPayload = {
  driver_license_number: string;
  license_expiry: string;
  license_issue_date: string;
  license_region: string;
  cdl_class: string;
  license_issuing_country?: string | null;
  endorsements?: string | null;
  restrictions?: string | null;
  conditions?: string | null;
  staged_front_token?: string | null;
  staged_back_token?: string | null;
};

export async function renewPersonLicence(personId: number, payload: LicenceRenewalPayload): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/licence/renew`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PeoplePatchResult>(res);
}

export type TemporaryLicenceStage = {
  session: string;
  staged_token: string;
  extract_status: string;
  fields: Record<string, string>;
  /** Informational notes from the licence barcode parser; never blocking. */
  warnings?: { code?: string; message?: string; field?: string }[];
};

/** Step 1 for a temporary licence: stage the document and hydrate any fields its barcode gives. Saves nothing. */
export async function stageTemporaryLicence(personId: number, file: File): Promise<TemporaryLicenceStage> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/licence/temporary/stage`, { method: "POST", body: form });
  return handle<TemporaryLicenceStage>(res);
}

export type TemporaryLicencePayload = {
  licence_number: string;
  issuing_region: string;
  issue_date: string;
  expiry_date: string;
  issuing_country?: string | null;
  licence_class?: string | null;
  restrictions?: string | null;
  conditions?: string | null;
  staged_token: string;
};

export async function recordTemporaryLicence(personId: number, payload: TemporaryLicencePayload): Promise<PeoplePatchResult> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/licence/temporary`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handle<PeoplePatchResult>(res);
}

export type LicenceHistoryDoc = {
  id: number;
  doc_type: string;
  file_id: number | null;
  is_active: boolean;
  is_current: boolean;
  created_at: string;
  retired_at: string | null;
  retired_reason: string | null;
  link_basis: string | null;
};

export type LicenceHistoryEntry = {
  credential_id: number;
  credential_type: string;
  is_current: boolean;
  number: string | null;
  region: string | null;
  country: string | null;
  class: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  front: LicenceHistoryDoc | null;
  back: LicenceHistoryDoc | null;
  temporary_evidence: LicenceHistoryDoc | null;
  recorded_at: string | null;
  recorded_basis: string | null;
  replaced_at: string | null;
  /** Evidence recorded before 2026-12-07 (automatic identity matching, since discontinued); shown as written. */
  identity_verification: { outcome: string; manual_verification_reason: string | null; at: string } | null;
  ownership_confirmation: { confirmed: boolean; statement: string; confirmed_by_user_id: number | null; at: string } | null;
  verified_by_user_id: number | null;
  verified_at: string | null;
};

export type LicenceHistory = { entries: LicenceHistoryEntry[]; unlinked_documents: LicenceHistoryDoc[] };

export async function getLicenceHistory(personId: number): Promise<LicenceHistory> {
  const res = await fetchWithTenant(`${API_BASE}/people/${personId}/licence/history`);
  return handle<LicenceHistory>(res);
}

// ---- Test department routing (2026-12-14) ----
export type RoutingPreview = { department: string; label: string; sender: string | null; mailbox_id: number | null; reason_code: string; reason: string; can_send: boolean; fingerprint: string };
export type RoutingTestItem = {
  request_id: number; department: string; department_label: string; state: string; state_label: string; failed: boolean; in_progress: boolean; accepted: boolean;
  delivery_confirmed: boolean; reason: string | null; error: string | null; sender: string | null; to: string | null; created_at: string; finished_at: string | null;
  attempts: number | null; resolved?: boolean;
};
export type RoutingTestDetail = RoutingTestItem & { history: { requests: { attempts: { attempt_no: number; outcome: string | null; error_class: string | null; provider_code: string | null; sender_address: string }[] }[] } };
export const emailRoutingPreview = (department: string) => emailCall<RoutingPreview>(`/routing-test/preview?department=${encodeURIComponent(department)}`, "GET");
export const emailRoutingRecent = () => emailCall<{ items: RoutingTestItem[] }>("/routing-test/recent", "GET");
export const emailRoutingStatus = (id: number) => emailCall<RoutingTestDetail>(`/routing-test/${id}`, "GET");
export const emailRoutingSend = (body: { department: string; to: string; expected_fingerprint: string }) =>
  emailCall<{ request_id: number; state: string; state_label: string; sender: string; department: string }>("/routing-test", "POST", body);

/* Fleet (owner 2026-12-16): yard edit/delete, duplicate warning, status with reason, registration/insurance files. */
export async function updateTerminal(id: number, body: Record<string, string | null>) {
  const res = await fetchWithTenant(`${API_BASE}/terminals/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  return handle<TerminalOption>(res);
}
export async function deleteTerminal(id: number) {
  const res = await fetchWithTenant(`${API_BASE}/terminals/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error((await res.text()) || res.statusText);
}
export type FleetDuplicate = {
  id: number; unit_number: string; vin: string | null; year: number | null; make: string | null; model: string | null;
  plate_number: string | null; plate_region: string | null; registered_owner_name: string | null; plate_owner_name: string | null;
  status: string; vin_match: boolean; plate_match: boolean;
};
export async function findFleetDuplicates(kind: RegistrationKind, q: { vin: string; plate: string; excludeId?: number }) {
  const p = new URLSearchParams({ vin: q.vin, plate: q.plate });
  if (q.excludeId) p.set("exclude_id", String(q.excludeId));
  const res = await fetchWithTenant(`${API_BASE}/${kind}/duplicate-check?${p}`);
  return handle<FleetDuplicate[]>(res);
}
export async function changeFleetStatus(kind: RegistrationKind, id: number, status: string, reason: string) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/status`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status, reason }) });
  return handle<{ id: number; status: string }>(res);
}
export type FleetStatusChange = { from: string; to: string; reason: string | null; by: string | null; at: string };
export async function getFleetStatusHistory(kind: RegistrationKind, id: number) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/status-history`);
  return handle<FleetStatusChange[]>(res);
}
export type FleetFileType = "registration" | "insurance" | `permit_${number}`;
export async function getFleetFileInfo(kind: RegistrationKind, id: number, type: FleetFileType) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/files/${type}`);
  return handle<SavedRegistrationDocument | null>(res);
}
export async function getFleetFile(kind: RegistrationKind, id: number, type: FleetFileType) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/files/${type}/content`);
  if (!res.ok) throw new Error("File not found");
  return res.blob();
}
export async function uploadFleetFile(kind: RegistrationKind, id: number, type: FleetFileType, file: File) {
  const body = new FormData();
  body.append("file", file);
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/files/${type}`, { method: "POST", body });
  return handle<{ id: number }>(res);
}
export async function emailFleetFile(kind: RegistrationKind, id: number, type: FleetFileType, to: string, note: string) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/files/${type}/email`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ to, note }) });
  return handle<{ queued: boolean }>(res);
}

export type FleetPermit = { id: number; permit_type: string; expiry_date: string | null; starting: boolean; has_file: boolean };
export async function listFleetPermits(kind: RegistrationKind, id: number) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/permits`);
  return handle<FleetPermit[]>(res);
}
export async function saveFleetPermits(kind: RegistrationKind, id: number, items: { permit_type: string; expiry_date: string | null }[]) {
  const res = await fetchWithTenant(`${API_BASE}/${kind}/${id}/permits`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items }) });
  return handle<FleetPermit[]>(res);
}

// ---- WhatsApp test transport (Demo only; docs/messaging/MASTER.md) ----
export type WhatsAppConnection = {
  configured: boolean; webhook_url: string; phone_number_id?: string; waba_id?: string; test_recipient?: string;
  api_version?: string; webhook_verified_at?: string | null; verify_token?: string;
};
export type WhatsAppConnectionInput = { phone_number_id: string; waba_id: string; test_recipient: string; access_token: string; app_secret: string; api_version: string };
export type WhatsAppEntry = { id: number; direction: "out" | "in"; number: string; type: string; body: string | null; status: string; error: string | null; at: string };

async function whatsappCall<T>(path: string, method: string, body?: unknown): Promise<T> {
  const res = await fetchWithTenant(`${API_BASE}/whatsapp-test/${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 204) return undefined as T;
  return handle<T>(res);
}
export const getWhatsAppConnection = () => whatsappCall<WhatsAppConnection>("connection", "GET");
export const saveWhatsAppConnection = (input: WhatsAppConnectionInput) => whatsappCall<WhatsAppConnection>("connection", "PUT", input);
export const subscribeWhatsApp = () => whatsappCall<void>("subscribe", "POST");
export const sendWhatsAppTest = () => whatsappCall<{ id: number; status: string }>("send", "POST");
export const listWhatsAppMessages = () => whatsappCall<WhatsAppEntry[]>("messages", "GET");
