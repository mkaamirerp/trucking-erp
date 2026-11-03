"""Resolve auth cookie Domain attribute from settings (EC2 sets COOKIE_DOMAIN explicitly)."""

from __future__ import annotations

from app.core.config import settings


def effective_cookie_domain() -> str | None:
    """
    When COOKIE_DOMAIN is set (e.g. .truckerp.me on EC2), use it.
    When unset or empty, return None so Set-Cookie is host-only (local demo.localhost dev).
    """
    raw = (settings.cookie_domain or "").strip()
    return raw or None
