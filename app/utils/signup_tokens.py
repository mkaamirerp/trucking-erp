"""Signed, stateless tokens for the signup flow ("draft until OTP, commit at OTP").

Nothing about a signup is stored in the database before the owner proves the email with the OTP; the
intake link, the continuation cookie and the signup draft cookie are all signed JWTs.

Signing key = HMAC(JWT secret, "workspace-signup"), so these tokens can never be accepted as login tokens
(different key) and login tokens can never be accepted here. The ``purpose`` claim is enforced on decode.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.core.config import settings

PURPOSE_INTAKE = "wi_intake"  # emailed link, 24 h
PURPOSE_CONTINUE = "wi_continue"  # continuation cookie, 2 h
PURPOSE_DRAFT = "wi_draft"  # signup draft cookie, 15 min
PURPOSE_RECOVER = "wi_recover"  # returning-owner verification link, 30 min (2026-12-14)

TTL_INTAKE = timedelta(hours=24)
TTL_CONTINUE = timedelta(hours=2)
TTL_DRAFT = timedelta(minutes=15)
TTL_RECOVER = timedelta(minutes=30)

COOKIE_DRAFT = "wi_draft"

_KEY_PURPOSE = b"workspace-signup"


class SignupTokenError(Exception):
    """Token missing, tampered, expired or of the wrong purpose."""


def _signing_key() -> bytes:
    secret = (settings.jwt_secret or "").strip()
    if not secret:
        raise RuntimeError("JWT_SECRET is not configured")
    return hmac.new(secret.encode("utf-8"), _KEY_PURPOSE, hashlib.sha256).digest()


def encode_signup_token(purpose: str, data: dict[str, Any], ttl: timedelta) -> str:
    now = datetime.now(timezone.utc)
    claims: dict[str, Any] = dict(data)
    claims["purpose"] = purpose
    claims["iat"] = int(now.timestamp())
    claims["exp"] = int((now + ttl).timestamp())
    return jwt.encode(claims, _signing_key(), algorithm="HS256")


def decode_signup_token(token: str | None, purpose: str) -> dict[str, Any]:
    """Verify signature, expiry and purpose. Raises SignupTokenError on any failure."""
    if not token or not isinstance(token, str):
        raise SignupTokenError("missing")
    try:
        claims = jwt.decode(
            token,
            _signing_key(),
            algorithms=["HS256"],
            options={"require": ["exp", "purpose"]},
        )
    except jwt.InvalidTokenError as exc:
        raise SignupTokenError("invalid") from exc
    if claims.get("purpose") != purpose:
        raise SignupTokenError("wrong_purpose")
    return claims


_INTAKE_KEYS = ("first_name", "last_name", "email", "phone_number", "company_name", "selected_package_code")


def intake_fields_from_claims(claims: dict[str, Any]) -> dict[str, str]:
    return {k: str(claims.get(k) or "") for k in _INTAKE_KEYS}


def attempt_id_from_claims(claims: dict[str, Any] | None) -> str | None:
    """The random id of one signup attempt (set when the intake link is issued; carried by the link, the continuation cookie and the
    draft cookie). Tokens issued before 2026-12-14 have none and cannot be revoked (they expire within 24 h)."""
    aid = (claims or {}).get("aid")
    return str(aid) if aid else None


def read_continuation_claims(request) -> dict[str, Any] | None:
    """Raw verified claims of the wi_continue cookie (includes the attempt id), or None."""
    from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME

    try:
        return decode_signup_token(request.cookies.get(WORKSPACE_INTAKE_COOKIE_NAME), PURPOSE_CONTINUE)
    except SignupTokenError:
        return None


def read_continuation_cookie(request) -> dict[str, str] | None:
    """Verified intake fields from the wi_continue cookie, or None (missing / tampered / expired)."""
    from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME

    try:
        claims = decode_signup_token(request.cookies.get(WORKSPACE_INTAKE_COOKIE_NAME), PURPOSE_CONTINUE)
    except SignupTokenError:
        return None
    return intake_fields_from_claims(claims)


def read_draft_cookie(request) -> dict[str, Any] | None:
    """Verified signup draft from the wi_draft cookie, or None (missing / tampered / expired)."""
    try:
        return decode_signup_token(request.cookies.get(COOKIE_DRAFT), PURPOSE_DRAFT)
    except SignupTokenError:
        return None
