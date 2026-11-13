"""tools/reset_platform_password.py: company users reset in the company DB, never platform_users."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

TOOL = Path(__file__).resolve().parents[1] / "tools" / "reset_platform_password.py"
spec = importlib.util.spec_from_file_location("reset_platform_password_tool", TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def test_tenant_mode_company_resets_in_company_db() -> None:
    assert tool.decide_target(slug="acme", tenant_auth_mode="tenant", is_platform_admin=False) == "tenant_users"


def test_company_slug_wins_even_for_a_platform_admin_email() -> None:
    assert tool.decide_target(slug="acme", tenant_auth_mode="tenant", is_platform_admin=True) == "tenant_users"


def test_platform_mode_company_is_refused_not_written_to_platform_users() -> None:
    with pytest.raises(tool.ResetRefused, match="not tenant-mode"):
        tool.decide_target(slug="legacy", tenant_auth_mode="platform", is_platform_admin=False)


def test_unknown_company_is_refused() -> None:
    with pytest.raises(tool.ResetRefused, match="company not found"):
        tool.decide_target(slug="nope", tenant_auth_mode=None, is_platform_admin=False)


def test_no_slug_only_for_platform_admins() -> None:
    assert tool.decide_target(slug=None, tenant_auth_mode=None, is_platform_admin=True) == "platform_users"
    with pytest.raises(tool.ResetRefused, match="not a platform admin"):
        tool.decide_target(slug=None, tenant_auth_mode=None, is_platform_admin=False)


def test_tenant_user_update_sets_hash_bumps_session_and_clears_reset_token() -> None:
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE tenant_users (id INTEGER PRIMARY KEY, email_norm TEXT, password_hash TEXT, "
                "session_version INTEGER NOT NULL DEFAULT 1, password_reset_token_hash TEXT, "
                "password_reset_expires_at TEXT, updated_at TEXT)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tenant_users (email_norm, password_hash, session_version, password_reset_token_hash) VALUES "
                "('owner@x.test', 'old', 3, 'tok'), ('other@x.test', 'keep', 1, NULL)"
            )
        )
        assert tool.set_tenant_user_password(conn, "owner@x.test", "new-hash") == 1
        assert tool.set_tenant_user_password(conn, "missing@x.test", "new-hash") == 0
        owner = conn.execute(text("SELECT password_hash, session_version, password_reset_token_hash FROM tenant_users WHERE email_norm='owner@x.test'")).one()
        other = conn.execute(text("SELECT password_hash, session_version FROM tenant_users WHERE email_norm='other@x.test'")).one()
    assert tuple(owner) == ("new-hash", 4, None)
    assert tuple(other) == ("keep", 1)
