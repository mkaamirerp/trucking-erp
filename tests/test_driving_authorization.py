"""Shared licence validation and derived driving authorization (owner 2026-12-07)."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services.person_credentials import (
    AUTH_EXPIRED, AUTH_INCOMPLETE, AUTH_MISSING, AUTH_VALID, AUTH_VALID_TEMPORARY, POLICY_NOT_ENFORCED,
    canonical_country, evaluate_driving_authorization, validate_cdl_fields,
)

TODAY = date(2026, 12, 7)


def perm(expiry=TODAY + timedelta(days=400), **kw):
    base = dict(number="S5231-47918-60725", region="ON", country="CA", issue_date=TODAY - timedelta(days=100),
                expiry_date=expiry, class_="AZ")
    base.update(kw)
    return SimpleNamespace(**base)


def temp(expiry=TODAY + timedelta(days=20), issued=TODAY - timedelta(days=5), verified=True, **kw):
    base = dict(number="T-1", region="ON", country="CA", issue_date=issued, expiry_date=expiry,
                verified_at=datetime.now(timezone.utc) if verified else None,
                verified_by_user_id=1 if verified else None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_complete_valid_permanent():
    a = evaluate_driving_authorization(perm(), None, TODAY)
    assert (a.status, a.authorized, a.source) == (AUTH_VALID, True, "permanent")
    assert set(a.as_dict()["policy_not_enforced"]) == set(POLICY_NOT_ENFORCED)


@pytest.mark.parametrize("override", [
    {"number": None}, {"region": None}, {"class_": None}, {"issue_date": None}, {"country": "US"},
    {"issue_date": TODAY + timedelta(days=1)}, {"issue_date": TODAY + timedelta(days=500)},
])
def test_incomplete_or_inconsistent_credential_is_never_valid_even_with_a_future_expiry(override):
    a = evaluate_driving_authorization(perm(**override), None, TODAY)
    assert (a.status, a.authorized) == (AUTH_INCOMPLETE, False) and a.problems


def test_no_accepted_licence_image_is_not_valid():
    a = evaluate_driving_authorization(perm(), None, TODAY, permanent_evidence_ok=False)
    assert (a.status, a.authorized) == (AUTH_INCOMPLETE, False) and "image" in a.reason


def test_expired_permanent_alone_is_not_authorization():
    a = evaluate_driving_authorization(perm(TODAY - timedelta(days=1)), None, TODAY)
    assert (a.status, a.authorized) == (AUTH_EXPIRED, False) and "expired on 2026-12-06" in a.reason


def test_verified_evidenced_temporary_covers_an_expired_permanent():
    a = evaluate_driving_authorization(perm(TODAY - timedelta(days=30)), temp(), TODAY)
    assert (a.status, a.authorized, a.source) == (AUTH_VALID_TEMPORARY, True, "temporary")


@pytest.mark.parametrize("t,ev", [
    (temp(verified=False), True), (temp(expiry=TODAY - timedelta(days=1)), True), (temp(issued=TODAY + timedelta(days=1)), True),
    (temp(), False), (temp(region=None), True), (temp(number=""), True),
])
def test_unverified_expired_unissued_or_unevidenced_temporary_does_not_count(t, ev):
    a = evaluate_driving_authorization(perm(TODAY - timedelta(days=1)), t, TODAY, temporary_evidence_ok=ev)
    assert not a.authorized


def test_missing_and_temporary_alone():
    assert evaluate_driving_authorization(None, None, TODAY).status == AUTH_MISSING
    assert evaluate_driving_authorization(None, temp(), TODAY).status == AUTH_VALID_TEMPORARY


# ---- shared validation and canonical country ----------------------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [("CA", "CA"), ("can", "CA"), ("Canada", "CA"), ("USA", "US"), ("United States", "US"),
                                          ("mx", None), ("ZZ", None), ("Narnia", None), ("", None), (None, None)])
def test_canonical_country(raw, expected):
    assert canonical_country(raw) == expected


def good(**kw):
    f = {"driver_license_number": "S5231-47918-60725", "license_region": "ON", "license_issuing_country": "CA",
         "license_issue_date": "2022-03-14", "license_expiry": "2027-03-14", "cdl_class": "AZ"}
    f.update(kw)
    return f


def codes(**kw):
    return {p.code for p in validate_cdl_fields(good(**kw), TODAY)}


def test_validation_accepts_a_good_licence_and_catches_each_rule():
    assert codes() == set()
    assert "license_country_region_conflict" in codes(license_issuing_country="US")
    assert "license_country_invalid" in codes(license_issuing_country="Narnia")
    assert "license_country_invalid" in codes(license_issuing_country="ZZ")      # arbitrary two-letter code
    assert "license_region_invalid" in codes(license_region="XX", license_issuing_country="CA")
    assert "license_region_invalid" in codes(license_region="Ontario")          # full names are not codes
    assert "license_region_invalid" not in codes(license_region="tx", license_issuing_country="US")
    assert "license_issue_in_future" in codes(license_issue_date="2027-01-01")
    assert "license_issue_after_expiry" in codes(license_issue_date="2028-01-01")
    assert "license_date_invalid:license_expiry" in codes(license_expiry="31/02/2027")
    assert {"license_number_missing", "license_class_missing"} <= codes(driver_license_number="", cdl_class=None)
    # recognised equivalents are the same country, not a conflict
    assert codes(license_issuing_country="Canada") == set() and codes(license_issuing_country="CAN") == set()


def test_hard_vs_soft():
    hard = {p.code for p in validate_cdl_fields(good(license_issue_date="2028-01-01", cdl_class=None), TODAY) if p.hard}
    assert hard == {"license_issue_after_expiry", "license_issue_in_future"}  # a missing class is soft (does not refuse hiring)


def test_staged_token_is_bound_to_tenant_person_side_and_expiry(monkeypatch):
    import time

    from app.core.config import settings
    from app.services import people_licence_renewal as plr

    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret")
    key = "demo/people_docs/person/147/licence_renewal_staging/1-abc/x.jpg"
    tok = plr.sign_stage({"t": 1, "p": 147, "s": "1-abc", "side": "back", "k": key, "h": "0" * 64, "e": int(time.time()) + 60})
    ok = plr.open_stage(tok, tenant_id=1, tenant_slug="demo", person_id=147, side="back")
    assert ok["k"] == key
    for kwargs in ({"person_id": 148}, {"tenant_id": 2}, {"side": "front"}, {"tenant_slug": "other"}):
        args = dict(tenant_id=1, tenant_slug="demo", person_id=147, side="back")
        args.update(kwargs)
        with pytest.raises(plr.StagingError):
            plr.open_stage(tok, **args)
    with pytest.raises(plr.StagingError):  # tampered signature
        plr.open_stage(tok[:-3] + "AAA", tenant_id=1, tenant_slug="demo", person_id=147, side="back")
    old = plr.sign_stage({"t": 1, "p": 147, "s": "1-abc", "side": "back", "k": key, "h": "0" * 64, "e": int(time.time()) - 5})
    with pytest.raises(plr.StagingError):
        plr.open_stage(old, tenant_id=1, tenant_slug="demo", person_id=147, side="back")


def test_image_content_is_checked_not_the_declared_type():
    import io

    from PIL import Image

    from app.services import people_licence_renewal as plr

    buf = io.BytesIO()
    Image.new("RGB", (640, 400), "white").save(buf, "PNG")
    assert plr.validate_image_bytes(buf.getvalue())[1] == ".png"
    with pytest.raises(plr.StagingError):
        plr.validate_image_bytes(b"GIF89a not an image at all")
    tiny = io.BytesIO()
    Image.new("RGB", (40, 40)).save(tiny, "JPEG")
    with pytest.raises(plr.StagingError):
        plr.validate_image_bytes(tiny.getvalue())


@pytest.mark.asyncio
async def test_start_gate_blocks_assigned_trip_when_licence_lapsed_but_never_touches_in_progress(monkeypatch):
    from fastapi import HTTPException

    from app.services import trips

    async def lock(db, tenant_id, trip_id):
        return SimpleNamespace(status=state["status"], person_id=7)

    async def blocked(db, tenant_id, person_id):
        return "Driving licence expired on 2026-12-06"

    async def current(db, tenant_id, trip_id):
        return "CURRENT"

    state = {"status": "assigned"}
    monkeypatch.setattr(trips, "_lock_trip_for_mutation", lock)
    monkeypatch.setattr(trips, "person_assignment_block_reason", blocked)
    monkeypatch.setattr(trips, "get_trip_detail", current)
    kw = dict(signal_source="dispatcher_manual", reason_note=None, signal_at=None, actor_user_id=1, actor_label="t")
    with pytest.raises(HTTPException) as exc:
        await trips.start_trip_execution_from_signal(None, 1, 5, **kw)
    assert exc.value.status_code == 409 and exc.value.detail["code"] == "DRIVER_NOT_ASSIGNABLE"
    # a trip already carrying freight is returned as is: never cancelled, unassigned or re-judged
    state["status"] = "in_progress"
    assert await trips.start_trip_execution_from_signal(None, 1, 5, **kw) == "CURRENT"
