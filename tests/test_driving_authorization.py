"""Derived driving authorization (owner 2026-12-07): expired permanent licence alone never authorizes driving."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.services.person_credentials import (
    AUTH_EXPIRED, AUTH_INCOMPLETE, AUTH_MISSING, AUTH_VALID, AUTH_VALID_TEMPORARY, evaluate_driving_authorization,
)

TODAY = date(2026, 12, 7)


def perm(expiry):
    return SimpleNamespace(expiry_date=expiry)


def temp(expiry, issued=TODAY - timedelta(days=5), verified=True):
    return SimpleNamespace(expiry_date=expiry, issue_date=issued, verified_at=datetime.now(timezone.utc) if verified else None)


def test_valid_permanent():
    a = evaluate_driving_authorization(perm(TODAY + timedelta(days=1)), None, TODAY)
    assert (a.status, a.authorized, a.source) == (AUTH_VALID, True, "permanent")


def test_expired_permanent_alone_is_not_authorization():
    a = evaluate_driving_authorization(perm(TODAY - timedelta(days=1)), None, TODAY)
    assert (a.status, a.authorized) == (AUTH_EXPIRED, False) and "expired on 2026-12-06" in a.reason


def test_verified_temporary_covers_an_expired_permanent():
    a = evaluate_driving_authorization(perm(TODAY - timedelta(days=30)), temp(TODAY + timedelta(days=20)), TODAY)
    assert (a.status, a.authorized, a.source) == (AUTH_VALID_TEMPORARY, True, "temporary")


def test_unverified_or_expired_temporary_does_not_count():
    assert not evaluate_driving_authorization(perm(TODAY - timedelta(days=1)), temp(TODAY + timedelta(days=9), verified=False), TODAY).authorized
    assert not evaluate_driving_authorization(perm(TODAY - timedelta(days=1)), temp(TODAY - timedelta(days=1)), TODAY).authorized
    assert not evaluate_driving_authorization(perm(TODAY - timedelta(days=1)), temp(TODAY + timedelta(days=9), issued=TODAY + timedelta(days=1)), TODAY).authorized


def test_missing_and_incomplete():
    assert evaluate_driving_authorization(None, None, TODAY).status == AUTH_MISSING
    assert evaluate_driving_authorization(perm(None), None, TODAY).status == AUTH_INCOMPLETE


def test_temporary_alone_valid_when_no_permanent_yet():
    assert evaluate_driving_authorization(None, temp(TODAY + timedelta(days=3)), TODAY).status == AUTH_VALID_TEMPORARY


def test_staged_licence_keys_are_scoped_to_one_tenant_and_person():
    from app.services.people_licence_renewal import staged_key_is_valid as ok

    good = "demo/people_docs/person/147/licence_renewal_staging/ab12/cdl_back.jpg"
    assert ok("demo", 147, good)
    assert not ok("demo", 148, good)                      # another person
    assert not ok("other", 147, good)                     # another tenant
    assert not ok("demo", 147, good.replace("/ab12/", "/../x/"))  # traversal
    assert not ok("demo", 147, None)
