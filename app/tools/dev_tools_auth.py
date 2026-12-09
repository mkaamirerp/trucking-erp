"""
Temporary dev-only auth for /api/v1/tools. Simple password + signed cookie.
No RBAC, no DB, no SSM required. Will be removed later.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import Request
from fastapi import HTTPException

COOKIE_NAME = "truckerp_tools_unlocked"

# No default password or secret (the repo is public). Each comes from the environment (TOOLS_DEV_PASSWORD /
# TOOLS_DEV_SECRET) or from a server-only file <LOCAL_STORAGE_DIR>/_devtools/{password,secret}. If either is missing
# the tools stay locked. When both exist, the read-only DB inspector is also available on Demo (owner 2026-12-09).


def _read(env_name: str, file_name: str) -> str:
    v = os.environ.get(env_name, "").strip()
    base = os.environ.get("LOCAL_STORAGE_DIR", "").strip()
    if v or not base:
        return v
    try:
        return (Path(base) / "_devtools" / file_name).read_text().strip()
    except OSError:
        return ""


def _get_secret() -> str:
    return _read("TOOLS_DEV_SECRET", "secret")


def _get_password() -> str:
    return _read("TOOLS_DEV_PASSWORD", "password")


def tools_configured() -> bool:
    return bool(_get_password() and _get_secret())


def _get_max_age() -> int:
    return int(os.environ.get("TOOLS_DEV_MAX_AGE_SECONDS", "3600"))


def verify_tools_password(password: str) -> bool:
    return tools_configured() and hmac.compare_digest(password.encode(), _get_password().encode())


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(_get_secret(), salt="dev-tools")


def make_cookie_value() -> str:
    return _serializer().dumps("unlocked")


def require_tools_unlocked(request: Request) -> None:
    raw = request.cookies.get(COOKIE_NAME)
    if not raw or not tools_configured():
        raise HTTPException(status_code=401, detail="TOOLS_LOCKED")
    try:
        _serializer().loads(raw, max_age=_get_max_age())
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=401, detail="TOOLS_LOCKED")
