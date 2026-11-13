from datetime import datetime, timezone

from sqlalchemy.dialects import postgresql

from app.services import platform_cleanup as pc

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc)


def _sql(stmt) -> str:
    return str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_otp_tokens_expired_or_used_older_than_7_days():
    sql = _sql(pc.otp_tokens_delete_stmt(NOW))
    assert "expires_at < '2026-11-13 12:00:00+00:00'" in sql
    assert "consumed_at < '2026-11-06 12:00:00+00:00'" in sql
    assert "superseded_at < '2026-11-06 12:00:00+00:00'" in sql
    assert " OR " in sql


def test_login_challenges_expired_more_than_one_day_ago():
    sql = _sql(pc.login_challenges_delete_stmt(NOW))
    assert "expires_at < '2026-11-12 12:00:00+00:00'" in sql


def test_intake_requests_all_rows():
    sql = _sql(pc.intake_requests_delete_stmt())
    assert "WHERE" not in sql


def test_onboarding_payloads_only_without_tenant():
    sql = _sql(pc.onboarding_payloads_delete_stmt())
    assert "tenant_id IS NULL" in sql
