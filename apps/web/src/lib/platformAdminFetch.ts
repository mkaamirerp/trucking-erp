/**
 * Centralized fetch for /api/v1/platform/* . Auth is the httpOnly platform admin session cookie
 * (sign in with email + password + emailed code); there is no key in the browser.
 */

const API_BASE = (import.meta.env.VITE_API_BASE || "/api/v1").replace(/\/$/, "");

let sessionSignedIn = false;

/** Set by PlatformShellLayout once /platform/auth/me confirms the session cookie. */
export function setPlatformAdminSignedIn(v: boolean): void {
  sessionSignedIn = v;
}

export function hasPlatformAdminCredentials(): boolean {
  return sessionSignedIn;
}

export type PlatformAdminMe = { id: number; email: string; is_super_admin: boolean; must_change_password?: boolean };

export async function platformAdminMe(): Promise<PlatformAdminMe | null> {
  try {
    const res = await fetch(`${API_BASE}/platform/auth/me`, { credentials: "same-origin" });
    if (!res.ok) return null;
    return (await res.json()) as PlatformAdminMe;
  } catch {
    return null;
  }
}

export type PlatformAdminStepResult =
  | { ok: true; challengeId: string }
  | { ok: false; message: string; turnstileSiteKey?: string | null; restart?: boolean };

type ErrBody = { detail?: unknown };

function parseError(status: number, body: ErrBody): { message: string; turnstileSiteKey?: string | null; reason?: string } {
  const d = body.detail;
  if (d && typeof d === "object") {
    const o = d as { detail?: string; reason?: string; turnstile_site_key?: string | null };
    return { message: o.detail ?? `Request failed (${status}).`, turnstileSiteKey: o.turnstile_site_key, reason: o.reason };
  }
  return { message: typeof d === "string" ? d : `Request failed (${status}).` };
}

async function postJson(path: string, payload: unknown): Promise<Response | null> {
  try {
    return await fetch(`${API_BASE}${path}`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    return null;
  }
}

async function codeStep(path: string, payload: unknown): Promise<PlatformAdminStepResult> {
  const res = await postJson(path, payload);
  if (!res) return { ok: false, message: "Could not reach the API." };
  if (res.ok) return { ok: true, challengeId: ((await res.json()) as { challenge_id: string }).challenge_id };
  if (res.status === 429) return { ok: false, message: "Too many attempts. Try again later." };
  const err = parseError(res.status, (await res.json().catch(() => ({}))) as ErrBody);
  if (res.status === 401) return { ok: false, message: "Invalid email or password." };
  if (res.status === 403) {
    return { ok: false, message: "Complete the verification below, then sign in again.", turnstileSiteKey: err.turnstileSiteKey };
  }
  return { ok: false, message: err.message };
}

/** Step 1: password. On success an email with a 6-digit code has been sent; no session yet. */
export function platformAdminLogin(email: string, password: string, turnstileToken?: string | null) {
  return codeStep("/platform/auth/login", { email, password, turnstile_token: turnstileToken ?? undefined });
}

export function platformAdminResendCode(challengeId: string) {
  return codeStep("/platform/auth/resend-code", { challenge_id: challengeId });
}

/** Step 2: the emailed code. Sets the httpOnly session cookie on success. */
export async function platformAdminVerifyCode(
  challengeId: string,
  code: string,
): Promise<{ ok: true; me: PlatformAdminMe } | { ok: false; message: string; restart: boolean }> {
  const res = await postJson("/platform/auth/verify-code", { challenge_id: challengeId, code });
  if (!res) return { ok: false, message: "Could not reach the API.", restart: false };
  if (res.ok) return { ok: true, me: (await res.json()) as PlatformAdminMe };
  if (res.status === 429) return { ok: false, message: "Too many attempts. Try again later.", restart: false };
  const err = parseError(res.status, (await res.json().catch(() => ({}))) as ErrBody);
  return { ok: false, message: err.message, restart: err.reason === "too_many_attempts" };
}

export async function platformAdminLogout(): Promise<void> {
  try {
    await fetch(`${API_BASE}/platform/auth/logout`, { method: "POST", credentials: "same-origin" });
  } catch {
    /* cookie expires on its own */
  }
}

export class PlatformAdminUnauthorizedError extends Error {
  override readonly name = "PlatformAdminUnauthorizedError";
  constructor(message = "Unauthorized. Sign in again.") {
    super(message);
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class PlatformAdminHttpError extends Error {
  override readonly name = "PlatformAdminHttpError";
  constructor(
    message: string,
    public readonly status: number,
    public readonly bodyText: string,
  ) {
    super(message);
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

/**
 * @param path Path after /api/v1, e.g. `/platform/tenants` or `/platform/tenants/1`.
 */
export async function platformAdminFetch(path: string, init?: RequestInit): Promise<Response> {
  const rel = path.startsWith("/") ? path : `/${path}`;
  const url = `${API_BASE}${rel}`;

  const headers = new Headers(init?.headers);
  if (init?.body != null && !headers.has("Content-Type") && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(url, { ...init, headers, credentials: "same-origin" });

  if (res.status === 401) {
    throw new PlatformAdminUnauthorizedError();
  }

  return res;
}

/** Server says the last sign-in is too old for a price or grant change (403, text from require_fresh_signin). */
export function isFreshSigninRequired(status: number, message: string): boolean {
  return status === 403 && /sign in again \(with the emailed code\) before this change/i.test(message);
}

let reverifyHosts = 0;
let reverifyPending: Promise<boolean> | null = null;

/** The shell calls this on mount/unmount so a page without a shell (tests) never waits for a dialog nobody can answer. */
export function registerReverifyHost(): () => void {
  reverifyHosts += 1;
  return () => { reverifyHosts -= 1; };
}

/** Ask the signed-in admin to confirm with password + emailed code in a dialog over the current screen. True when confirmed. */
export function requestPlatformReverify(): Promise<boolean> {
  if (reverifyHosts === 0) return Promise.resolve(false);
  if (!reverifyPending) {
    const p = new Promise<boolean>((resolve) => {
      const done = (ok: boolean) => resolve(ok);
      window.dispatchEvent(new CustomEvent("platform-admin-reverify", { detail: { done } }));
    });
    reverifyPending = p;
    void p.finally(() => { if (reverifyPending === p) reverifyPending = null; });   // never keep an answered question around
  }
  return reverifyPending;
}

export async function platformAdminJson<T>(path: string, init?: RequestInit): Promise<T> {
  try {
    return await platformAdminJsonOnce<T>(path, init);
  } catch (e) {
    // The work on the page stays: confirm in a dialog, then repeat this one request (owner 2026-12-15).
    if (e instanceof PlatformAdminHttpError && isFreshSigninRequired(e.status, e.message) && (await requestPlatformReverify())) {
      return platformAdminJsonOnce<T>(path, init);
    }
    throw e;
  }
}

async function platformAdminJsonOnce<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await platformAdminFetch(path, init);
  const text = await res.text();
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const j = JSON.parse(text) as { detail?: unknown };
      if (typeof j.detail === "string") {
        msg = j.detail;
      } else if (j.detail != null && typeof j.detail === "object" && "detail" in j.detail) {
        const inner = (j.detail as { detail?: string }).detail;
        if (typeof inner === "string") msg = inner;
      }
    } catch {
      if (text) msg = text.slice(0, 200);
    }
    throw new PlatformAdminHttpError(msg, res.status, text);
  }
  if (!text) return undefined as T;
  return JSON.parse(text) as T;
}

/** Set a new password (required when an admin was given a temporary one). Keeps this session, ends all others. */
export async function platformAdminChangePassword(
  currentPassword: string,
  newPassword: string,
): Promise<{ ok: true; me: PlatformAdminMe } | { ok: false; message: string }> {
  try {
    const res = await fetch(`${API_BASE}/platform/auth/change-password`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    if (res.ok) return { ok: true, me: (await res.json()) as PlatformAdminMe };
    if (res.status === 429) return { ok: false, message: "Too many attempts. Try again later." };
    const body = (await res.json().catch(() => ({}))) as { detail?: unknown };
    if (res.status === 422) return { ok: false, message: "The new password must be at least 12 characters." };
    return { ok: false, message: typeof body.detail === "string" ? body.detail : "Could not change the password." };
  } catch {
    return { ok: false, message: "Could not reach the API." };
  }
}
