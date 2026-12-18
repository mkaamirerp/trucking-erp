"""Tenant Alembic graph: one root (tenant_baseline), one head, the pin agrees; the revision planner works on it."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from scripts.tenant_revision_plan import (
    RevisionPlanError,
    assert_target_matches_history,
    fuel_test_migrate_target,
    migration_target_for_request,
    upgrade_plan,
)

ROOT = Path(__file__).resolve().parents[1]
PIN = "fp01_fleet_permits"  # the head and the provisioning pin; a later Tenant migration moves both


@pytest.fixture(scope="module")
def script() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(ROOT / "alembic_tenant.ini")))


def test_exactly_one_head_and_one_root(script: ScriptDirectory) -> None:
    assert script.get_heads() == [PIN] or len(script.get_heads()) == 1
    assert script.get_bases() == ["tenant_baseline"]


def test_settings_pin_is_the_head(script: ScriptDirectory) -> None:
    from app.core.config import Settings

    assert [Settings.model_fields["tenant_alembic_target_rev"].default] == script.get_heads()


def test_empty_database_plan_runs_each_revision_once_and_ends_at_the_head(script: ScriptDirectory) -> None:
    plan = upgrade_plan(script, None, "head")
    assert plan[0] == "tenant_baseline" and plan[-1] == script.get_heads()[0]
    assert len(plan) == len(set(plan)) == len(list(script.walk_revisions()))


def test_head_request_resolves_and_explicit_target_is_validated(script: ScriptDirectory) -> None:
    head = script.get_heads()[0]
    assert migration_target_for_request(script, None, None) == "head"
    assert migration_target_for_request(script, None, head) == head
    assert migration_target_for_request(script, head, head) == head


def test_same_revision_is_a_noop_plan(script: ScriptDirectory) -> None:
    head = script.get_heads()[0]
    assert assert_target_matches_history(script, head, head) == []


def test_unknown_revision_is_refused(script: ScriptDirectory) -> None:
    with pytest.raises(RevisionPlanError, match="unknown revision"):
        assert_target_matches_history(script, None, "people_user_id_fmp")
    with pytest.raises(RevisionPlanError, match="unknown revision"):
        assert_target_matches_history(script, "pc01_payee_compensation", script.get_heads()[0])


def test_fuel_test_target_is_the_single_head(script: ScriptDirectory) -> None:
    head = script.get_heads()[0]
    assert fuel_test_migrate_target(script, None) == head
    assert fuel_test_migrate_target(script, head) == head


def test_demo_clone_default_revision_is_the_head(script: ScriptDirectory) -> None:
    from scripts.demo_clone_runner import DEFAULT_DEMO_CLONE_TENANT_REVISION

    assert DEFAULT_DEMO_CLONE_TENANT_REVISION == script.get_heads()[0]


def test_no_history_helper_modules_or_pending_directory_remain() -> None:
    assert sorted(p.name for p in (ROOT / "alembic_tenant" / "versions").glob("*.py")) == ["ag01_agreement_tables.py", "au01_one_audit_trail.py", "au02_audit_no_truncate.py", "co01_company_operating_name.py", "cur01_currency_iso.py", "em01_company_email_settings.py", "em02_company_mailboxes.py", "em03_email_foundation.py", "fo01_fuel_owner_person.py", "fp01_fleet_permits.py", "pc02_pay_charges.py", "pf01_pay_frequency_no_default.py", "pr01_person_role_once.py", "py01_scenario_pay.py", "rr01_no_default_role.py", "tenant_baseline.py", "tl01_ny_tolls_by_mail_profile.py", "tl02_compensation_agreed_terms.py", "tl03_employee_id_series.py", "tl04_worker_type_driver_inc.py", "tl05_approved_person_and_worker_types.py", "tl06_compensation_currency.py", "tl07_payee_business.py", "tl08_drop_is_sample.py", "tl09_load_currency.py", "tl10_pay_run_bank_rate.py", "tl11_cdl_temporary.py", "wa01_whatsapp_test_transport.py"]
    assert not list((ROOT / "alembic_tenant").glob("*_ddl.py"))
    assert not (ROOT / "alembic_tenant" / "pending").exists()
