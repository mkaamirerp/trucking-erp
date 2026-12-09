"""
Temporary dev-only auth for /api/v1/tools. Simple password + signed cookie.
No RBAC, no DB, no SSM required. Will be removed later.
"""
from __future__ import annotations

import hmac
import os
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import Request
from fastapi import HTTPException

COOKIE_NAME = "truckerp_tools_unlocked"

# No default password or secret (the repo is public). Both TOOLS_DEV_PASSWORD and TOOLS_DEV_SECRET must be set in the
# environment; if either is missing the tools stay locked.


def _get_secret() -> str:
    return os.environ.get("TOOLS_DEV_SECRET", "").strip()


def _get_password() -> str:
    return os.environ.get("TOOLS_DEV_PASSWORD", "").strip()


def _configured() -> bool:
    return bool(_get_password() and _get_secret())


def _get_max_age() -> int:
    return int(os.environ.get("TOOLS_DEV_MAX_AGE_SECONDS", "3600"))


def verify_tools_password(password: str) -> bool:
    return _configured() and hmac.compare_digest(password.encode(), _get_password().encode())


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(_get_secret(), salt="dev-tools")


def make_cookie_value() -> str:
    return _serializer().dumps("unlocked")


def require_tools_unlocked(request: Request) -> None:
    raw = request.cookies.get(COOKIE_NAME)
    if not raw or not _configured():
        raise HTTPException(status_code=401, detail="TOOLS_LOCKED")
    try:
        _serializer().loads(raw, max_age=_get_max_age())
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=401, detail="TOOLS_LOCKED")
