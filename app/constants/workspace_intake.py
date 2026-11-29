"""Locked package identities for public workspace intake (architecture-level, not UI labels)."""

from __future__ import annotations

from typing import Final

WORKSPACE_INTAKE_PACKAGE_CODES: Final[frozenset[str]] = frozenset(
    {"FREE_TRIAL", "BASIC", "PRO", "ENTERPRISE"}
)

WORKSPACE_INTAKE_COOKIE_NAME: Final[str] = "workspace_intake_session"  # wi_continue signed cookie
