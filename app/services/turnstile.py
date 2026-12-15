"""Cloudflare Turnstile siteverify (optional; used after login password failure streaks)."""

from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TURNSTILE_SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def turnstile_enabled() -> bool:
    """The human check may be demanded only when BOTH keys exist: the secret to verify, the site key for the browser to show it.
    With only the secret, the server demanded a check the page could not display, a sign-in dead end (owner 2026-12-15)."""
    return bool((settings.turnstile_secret_key or "").strip() and (getattr(settings, "turnstile_site_key", None) or "").strip())


async def verify_turnstile_token(token: str | None) -> bool:
    secret = (settings.turnstile_secret_key or "").strip()
    if not secret:
        return False
    t = (token or "").strip()
    if not t:
        return False
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.post(
                TURNSTILE_SITEVERIFY_URL,
                data={"secret": secret, "response": t},
            )
            r.raise_for_status()
            body = r.json()
    except Exception as exc:
        logger.warning("turnstile_siteverify_error err=%s", exc)
        return False
    return bool(body.get("success"))
