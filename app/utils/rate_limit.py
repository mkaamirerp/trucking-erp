"""
In-memory rate limiting for selected public endpoints (verify-otp, resend-otp, forgot-password, login).

Limits are per IP and per identity (signup_id or email-hash, or tenant+email-hash for login) to prevent
brute-force and abuse. Uses a simple sliding-window counter; safe for single-instance deployment.
For multi-instance, use Redis or similar in front.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)


def _email_hash(email: str) -> str:
    """Stable hash for rate-limit key; avoids storing raw email."""
    return hashlib.sha256(email.lower().strip().encode("utf-8")).hexdigest()[:16]


def _phone_fingerprint_hash(digits: str) -> str:
    d = re.sub(r"\D", "", digits or "")
    if not d:
        return "empty"
    return hashlib.sha256(d.encode("utf-8")).hexdigest()[:16]


class SlidingWindowLimiter:
    """Per-key sliding window: allow up to `max_requests` in `window_seconds`."""

    def __init__(self, max_requests: int, window_seconds: float):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._timestamps: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def _clean(self, key: str, now: float) -> None:
        cutoff = now - self.window_seconds
        self._timestamps[key] = [t for t in self._timestamps[key] if t > cutoff]

    def is_blocked(self, key: str) -> bool:
        """True when the key already used all its slots. Records nothing (use record() to count an event)."""
        now = time.monotonic()
        with self._lock:
            self._clean(key, now)
            return len(self._timestamps[key]) >= self.max_requests

    def record(self, key: str) -> None:
        """Count one event against the key without checking."""
        now = time.monotonic()
        with self._lock:
            self._clean(key, now)
            self._timestamps[key].append(now)

    def allow(self, key: str) -> bool:
        """Return True if request is allowed, False if rate limited."""
        now = time.monotonic()
        with self._lock:
            self._clean(key, now)
            if len(self._timestamps[key]) >= self.max_requests:
                return False
            self._timestamps[key].append(now)
            return True

    def is_at_or_over_limit(self, key: str) -> bool:
        """True if this key already has max_requests events in the window (does not consume a slot)."""
        now = time.monotonic()
        with self._lock:
            self._clean(key, now)
            return len(self._timestamps[key]) >= self.max_requests

    def seconds_until_slot_available(self, key: str) -> float:
        """
        Seconds until the oldest in-window event expires and one slot could open.
        Call after allow() returned False (bucket full for this key) or when is_at_or_over_limit is True.
        """
        now = time.monotonic()
        with self._lock:
            self._clean(key, now)
            ts = self._timestamps[key]
            if not ts or len(ts) < self.max_requests:
                return 0.0
            oldest = min(ts)
            return max(0.0, oldest + self.window_seconds - now)

    def reset_key(self, key: str) -> bool:
        """Drop all timestamps for this key. Returns True if the key had any entries before reset."""
        with self._lock:
            had = bool(self._timestamps.get(key))
            self._timestamps.pop(key, None)
            return had


def _raise_login_rate_limited(limiter: SlidingWindowLimiter, key: str, message: str) -> None:
    """429 for POST /auth/login only: Retry-After + structured body for countdown UX."""
    retry_raw = limiter.seconds_until_slot_available(key)
    retry_sec = max(1, int(math.ceil(retry_raw)))
    retry_at = (datetime.now(timezone.utc) + timedelta(seconds=retry_sec)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raise HTTPException(
        status_code=429,
        detail={
            "detail": message,
            "retry_after_seconds": retry_sec,
            "retry_at": retry_at,
        },
        headers={"Retry-After": str(retry_sec)},
    )


# Per-IP limits (shared by verify and resend)
verify_otp_per_ip = SlidingWindowLimiter(max_requests=15, window_seconds=900)   # 15 per 15 min
resend_otp_per_ip = SlidingWindowLimiter(max_requests=5, window_seconds=900)   # 5 per 15 min

# Per-identity limits (signup_id or email-hash)
verify_otp_per_identity = SlidingWindowLimiter(max_requests=20, window_seconds=900)  # 20 per 15 min
resend_otp_per_identity = SlidingWindowLimiter(max_requests=3, window_seconds=300)     # 3 per 5 min

# Forgot-password: per IP and per email to prevent abuse

create_workspace_per_ip = SlidingWindowLimiter(max_requests=10, window_seconds=3600)  # 10 per hour per IP
create_workspace_per_user = SlidingWindowLimiter(max_requests=5, window_seconds=86400)  # 5 per day per user

# Login: per IP (same window density as verify_otp per IP) + per workspace identity (tenant + hashed email)
login_per_ip = SlidingWindowLimiter(max_requests=15, window_seconds=900)  # 15 per 15 min per IP
login_per_tenant_email = SlidingWindowLimiter(max_requests=5, window_seconds=3600)  # 5 per hour per tenant+email

# Distinct 429 copy so users (and support) can tell sign-in throttles from other limiters.
LOGIN_RATE_LIMIT_IP_DETAIL = (
    "Too many sign-in attempts from this network. Wait about 15 minutes, then try again."
)
LOGIN_RATE_LIMIT_TENANT_EMAIL_DETAIL = (
    "Too many sign-in attempts for this email on this workspace. Wait up to an hour, then try again."
)

# Login step-up OTP (NOT shared with signup verify/resend limiters; keys are login_step_up_* only)
login_step_up_issue_per_ip = SlidingWindowLimiter(max_requests=10, window_seconds=900)
login_step_up_issue_per_tenant_email = SlidingWindowLimiter(max_requests=5, window_seconds=3600)
login_step_up_verify_per_ip = SlidingWindowLimiter(max_requests=15, window_seconds=900)
login_step_up_verify_per_tenant_email = SlidingWindowLimiter(max_requests=20, window_seconds=900)

# Public workspace intake (landing): cheap, abuse-resistant
workspace_intake_submit_per_ip = SlidingWindowLimiter(max_requests=30, window_seconds=3600)  # per hour
workspace_intake_submit_per_email = SlidingWindowLimiter(max_requests=5, window_seconds=86400)  # per day
workspace_intake_submit_per_phone = SlidingWindowLimiter(max_requests=8, window_seconds=86400)  # per day (digits hash)
workspace_intake_consume_per_ip = SlidingWindowLimiter(max_requests=60, window_seconds=900)  # per 15 min
workspace_intake_check_per_ip = SlidingWindowLimiter(max_requests=40, window_seconds=900)
workspace_intake_check_per_email = SlidingWindowLimiter(max_requests=8, window_seconds=3600)
workspace_recover_per_ip = SlidingWindowLimiter(max_requests=10, window_seconds=3600)
workspace_recover_per_email = SlidingWindowLimiter(max_requests=3, window_seconds=3600)


def _client_ip(request: Request) -> str:
    return (request.client.host if request.client else "unknown") or "unknown"


def _identity_key(signup_id: str | None, email: str | None) -> str:
    """Single key for rate limiting by signup or email (hashed)."""
    if signup_id:
        return f"signup:{signup_id}"
    if email:
        return f"email:{_email_hash(email)}"
    return "anon"


async def rate_limit_verify_otp(request: Request) -> None:
    """Dependency: raises 429 if verify-otp is rate limited (per IP + per signup_id/email)."""
    ip = _client_ip(request)
    # We need identity from body; dependency runs before body is parsed in path. So we check IP only here,
    # and identity check is done inside the endpoint after parsing body. Alternatively we could use a
    # middleware that parses body for specific paths. Simplest: check IP in dependency; in endpoint we
    # check identity limit after we have payload. So this dependency only does IP.
    if not verify_otp_per_ip.allow(f"verify_ip:{ip}"):
        from fastapi import HTTPException
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")


async def rate_limit_resend_otp(request: Request) -> None:
    """Dependency: raises 429 if resend-otp is rate limited (per IP). Identity limit in endpoint."""
    ip = _client_ip(request)
    if not resend_otp_per_ip.allow(f"resend_ip:{ip}"):
        from fastapi import HTTPException
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")


def check_verify_otp_identity_limit(signup_id: str | None, email: str) -> None:
    """Call from verify_otp endpoint after parsing body. Raises 429 if over identity limit."""
    key = _identity_key(signup_id, email)
    if not verify_otp_per_identity.allow(f"verify_id:{key}"):
        from fastapi import HTTPException
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")


def check_resend_otp_identity_limit(signup_id: str | None, email: str) -> None:
    """Call from resend_otp endpoint after parsing body. Raises 429 if over identity limit."""
    key = _identity_key(signup_id, email)
    if not resend_otp_per_identity.allow(f"resend_id:{key}"):
        from fastapi import HTTPException
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")


def check_create_workspace_rate_limits(request: Request, platform_user_id: str) -> None:
    """Raises 429 if authenticated create-workspace limits exceeded."""
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not create_workspace_per_ip.allow(f"create_ws_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many workspace creations. Try again later.")
    if not create_workspace_per_user.allow(f"create_ws_user:{platform_user_id}"):
        raise HTTPException(
            status_code=429,
            detail="Too many workspace creations for this account. Try again later.",
        )


# Forgot-password abuse guard (owner 2026-12-15: no visible limit for people, but bots must not flood a mailbox or keep overwriting a
# user's valid reset link). All three are SILENT: the caller always gets the same generic 200, nothing is sent, so a bot learns nothing and
# a real person (one request, maybe two) never meets them.
forgot_cooldown_per_account = SlidingWindowLimiter(max_requests=1, window_seconds=60)      # at most 1 reset email per account per minute
forgot_hourly_per_account = SlidingWindowLimiter(max_requests=10, window_seconds=3600)     # at most 10 per account per hour
forgot_flood_per_ip = SlidingWindowLimiter(max_requests=30, window_seconds=900)            # one network asking for >30 resets in 15 min is a script


def forgot_password_may_send(request: Request, tenant_id: int, email_norm: str) -> bool:
    """True if a reset email may go out now. Never raises, never tells the caller why it said no (the log does)."""
    ip = _client_ip(request)
    acct = f"forgot_acct:{int(tenant_id)}:{_email_hash(email_norm or '')}"
    if not forgot_flood_per_ip.allow(f"forgot_ip:{ip}"):
        logger.warning("forgot_password.suppressed reason=ip_flood ip=%s", ip)
        return False
    if forgot_cooldown_per_account.is_blocked(acct):
        logger.info("forgot_password.suppressed reason=cooldown acct=%s", acct)
        return False
    if forgot_hourly_per_account.is_blocked(acct):
        logger.warning("forgot_password.suppressed reason=hourly acct=%s", acct)
        return False
    forgot_cooldown_per_account.record(acct)
    forgot_hourly_per_account.record(acct)
    return True


async def rate_limit_login_ip(request: Request) -> None:
    """Per-IP login throttle (POST /auth/login). Safe to call before tenant is known (apex host)."""
    ip = _client_ip(request)
    key = f"login_ip:{ip}"
    if not login_per_ip.allow(key):
        _raise_login_rate_limited(login_per_ip, key, LOGIN_RATE_LIMIT_IP_DETAIL)


async def rate_limit_login_tenant_email(request: Request, tenant_id: int, email_norm: str) -> None:
    """Per-workspace + email fingerprint throttle after tenant_id is known."""
    eh = _email_hash(email_norm or "")
    key = f"login_tid_mail:{int(tenant_id)}:{eh}"
    if not login_per_tenant_email.allow(key):
        _raise_login_rate_limited(login_per_tenant_email, key, LOGIN_RATE_LIMIT_TENANT_EMAIL_DETAIL)


async def check_login_tenant_email_not_blocked(request: Request, tenant_id: int, email_norm: str) -> None:
    """Sign-in per workspace+email limit, CHECK only (owner 2026-12-15): a successful sign-in, a sign-out, or a captcha prompt must not
    use up the allowance. Only failed sign-ins count, via record_login_tenant_email_failure()."""
    key = login_tenant_email_bucket_key(tenant_id, email_norm)
    if login_per_tenant_email.is_blocked(key):
        _raise_login_rate_limited(login_per_tenant_email, key, LOGIN_RATE_LIMIT_TENANT_EMAIL_DETAIL)


def record_login_tenant_email_failure(tenant_id: int, email_norm: str) -> None:
    """Count one failed sign-in (wrong password, unknown email, not a member) against the workspace+email limit."""
    login_per_tenant_email.record(login_tenant_email_bucket_key(tenant_id, email_norm))


def login_tenant_email_bucket_key(tenant_id: int, email_norm: str) -> str:
    """Same key shape as rate_limit_login_tenant_email (for read-only checks)."""
    eh = _email_hash(email_norm or "")
    return f"login_tid_mail:{int(tenant_id)}:{eh}"


def login_step_up_issue_tenant_email_bucket_key(tenant_id: int, email_norm: str) -> str:
    eh = _email_hash(email_norm or "")
    return f"login_step_up_issue_tid:{int(tenant_id)}:{eh}"


def login_step_up_verify_tenant_email_bucket_key(tenant_id: int, email_norm: str) -> str:
    eh = _email_hash(email_norm or "")
    return f"login_step_up_verify_tid:{int(tenant_id)}:{eh}"


def get_login_unlock_throttle_snapshot(tenant_id: int, email_norm: str) -> dict[str, dict[str, str | bool | int]]:
    """
    Read-only: tenant+email login + step-up buckets only (not login_per_ip).
    at_limit True means the user would get 429 from that bucket if they hit it again.
    """
    tid = int(tenant_id)
    specs: list[tuple[str, SlidingWindowLimiter, str]] = [
        ("login_per_tenant_email", login_per_tenant_email, login_tenant_email_bucket_key(tid, email_norm)),
        (
            "login_step_up_issue_per_tenant_email",
            login_step_up_issue_per_tenant_email,
            login_step_up_issue_tenant_email_bucket_key(tid, email_norm),
        ),
        (
            "login_step_up_verify_per_tenant_email",
            login_step_up_verify_per_tenant_email,
            login_step_up_verify_tenant_email_bucket_key(tid, email_norm),
        ),
    ]
    out: dict[str, dict[str, str | bool | int]] = {}
    for name, limiter, key in specs:
        at = limiter.is_at_or_over_limit(key)
        retry_raw = limiter.seconds_until_slot_available(key) if at else 0.0
        retry_sec = max(0, int(math.ceil(retry_raw))) if at else 0
        out[name] = {"key": key, "at_limit": at, "retry_after_seconds": retry_sec}
    return out


def clear_login_unlock_throttles_for_tenant_email(tenant_id: int, email_norm: str) -> dict[str, dict[str, str | bool]]:
    """
    Clear tenant+email buckets only (login POST + step-up issue/verify). Does not touch login_per_ip.
    Returns each limiter name, the key cleared, and whether that key had entries.
    """
    tid = int(tenant_id)
    specs: list[tuple[str, SlidingWindowLimiter, str]] = [
        ("login_per_tenant_email", login_per_tenant_email, login_tenant_email_bucket_key(tid, email_norm)),
        (
            "login_step_up_issue_per_tenant_email",
            login_step_up_issue_per_tenant_email,
            login_step_up_issue_tenant_email_bucket_key(tid, email_norm),
        ),
        (
            "login_step_up_verify_per_tenant_email",
            login_step_up_verify_per_tenant_email,
            login_step_up_verify_tenant_email_bucket_key(tid, email_norm),
        ),
    ]
    out: dict[str, dict[str, str | bool]] = {}
    for name, limiter, key in specs:
        had = limiter.reset_key(key)
        out[name] = {"key": key, "had_entries": had}
    return out


async def rate_limit_login(request: Request, tenant_id: int, email_norm: str) -> None:
    """Check login rate limits (per IP + per tenant + email fingerprint)."""
    await rate_limit_login_ip(request)
    await rate_limit_login_tenant_email(request, tenant_id, email_norm)


async def rate_limit_login_step_up_issue(request: Request, tenant_id: int, email_norm: str) -> None:
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not login_step_up_issue_per_ip.allow(f"login_step_up_issue_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")
    eh = _email_hash(email_norm or "")
    if not login_step_up_issue_per_tenant_email.allow(f"login_step_up_issue_tid:{int(tenant_id)}:{eh}"):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")


async def rate_limit_login_step_up_verify(request: Request, tenant_id: int, email_norm: str) -> None:
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not login_step_up_verify_per_ip.allow(f"login_step_up_verify_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")
    eh = _email_hash(email_norm or "")
    if not login_step_up_verify_per_tenant_email.allow(f"login_step_up_verify_tid:{int(tenant_id)}:{eh}"):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")


async def rate_limit_workspace_intake_submit(request: Request, email_norm: str, phone: str) -> None:
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not workspace_intake_submit_per_ip.allow(f"wi_submit_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    eh = _email_hash(email_norm)
    if not workspace_intake_submit_per_email.allow(f"wi_submit_email:{eh}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    ph = _phone_fingerprint_hash(phone)
    if ph != "empty" and not workspace_intake_submit_per_phone.allow(f"wi_submit_phone:{ph}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")


async def rate_limit_workspace_intake_check_email(request: Request, email_norm: str) -> None:
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not workspace_intake_check_per_ip.allow(f"wi_check_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    eh = _email_hash(email_norm)
    if not workspace_intake_check_per_email.allow(f"wi_check_email:{eh}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")


async def rate_limit_workspace_recover(request: Request, email_norm: str) -> None:
    """Returning-owner verification link requests: per address and per email (the link is an email we send)."""
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not workspace_recover_per_ip.allow(f"wi_recover_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    if not workspace_recover_per_email.allow(f"wi_recover_email:{_email_hash(email_norm)}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")


async def rate_limit_workspace_intake_consume(request: Request) -> None:
    from fastapi import HTTPException

    ip = _client_ip(request)
    if not workspace_intake_consume_per_ip.allow(f"wi_consume_ip:{ip}"):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
