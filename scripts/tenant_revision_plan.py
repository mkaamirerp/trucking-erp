"""Plan a tenant Alembic upgrade and reject unsafe multi-branch plans.

Used by scripts/tenant_upgrade_revision.sh. Does not connect to a database.
"""

from __future__ import annotations

from alembic.script import ScriptDirectory

LN01_FMP = "ln01_load_number_periods_fmp"
LN01_X5 = "ln01_load_number_periods_x5"
APPROVED_SPLIT_HEADS = frozenset({LN01_FMP, LN01_X5})

EQ01_FMP = "eq01_equipment_attachments_fmp"
EQ01_X5 = "eq01_equipment_attachments_x5"
APPROVED_EQ01_HEADS = frozenset({EQ01_FMP, EQ01_X5})

F02_FMP = "f02_trailer_placement_fmp"
F02_X5 = "f02_trailer_placement_x5"
APPROVED_F02_HEADS = frozenset({F02_FMP, F02_X5})

CP3_FMP = "dispatch_cp3_trip_movement_route_fmp"
CP3_X5 = "dispatch_cp3_trip_movement_route_x5"
APPROVED_CP3_HEADS = frozenset({CP3_FMP, CP3_X5})

RBAC_FMP = "rbac_policy_foundation_fmp"
RBAC_X5 = "rbac_policy_foundation_x5"
APPROVED_RBAC_HEADS = frozenset({RBAC_FMP, RBAC_X5})

PEOPLE_LIFECYCLE_FMP = "people_lifecycle_status_fmp"
PEOPLE_LIFECYCLE_X5 = "people_lifecycle_status_x5"
APPROVED_PEOPLE_LIFECYCLE_HEADS = frozenset({PEOPLE_LIFECYCLE_FMP, PEOPLE_LIFECYCLE_X5})

DROP_DOS_FMP = "drop_driver_onboarding_submissions_fmp"
DROP_DOS_X5 = "drop_driver_onboarding_submissions_x5"
APPROVED_DROP_DOS_HEADS = frozenset({DROP_DOS_FMP, DROP_DOS_X5})

DROP_DRIVERS_CONTACT_FMP = "drop_drivers_contact_columns_fmp"
DROP_DRIVERS_CONTACT_X5 = "drop_drivers_contact_columns_x5"
APPROVED_DROP_DRIVERS_CONTACT_HEADS = frozenset({DROP_DRIVERS_CONTACT_FMP, DROP_DRIVERS_CONTACT_X5})

PEOPLE_EMAIL_UNIQUE_FMP = "people_email_unique_fmp"
PEOPLE_EMAIL_UNIQUE_X5 = "people_email_unique_x5"
APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS = frozenset({PEOPLE_EMAIL_UNIQUE_FMP, PEOPLE_EMAIL_UNIQUE_X5})

DROP_DRIVERS_LICENSE_FMP = "drop_drivers_license_columns_fmp"
DROP_DRIVERS_LICENSE_X5 = "drop_drivers_license_columns_x5"
APPROVED_DROP_DRIVERS_LICENSE_HEADS = frozenset({DROP_DRIVERS_LICENSE_FMP, DROP_DRIVERS_LICENSE_X5})

PEOPLE_DIRECTORY_SCALAR_FMP = "people_directory_scalar_columns_fmp"
PEOPLE_DIRECTORY_SCALAR_X5 = "people_directory_scalar_columns_x5"
APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS = frozenset(
    {PEOPLE_DIRECTORY_SCALAR_FMP, PEOPLE_DIRECTORY_SCALAR_X5}
)

PEOPLE_DIRECTORY_EXPANSION_FMP = "people_directory_expansion_fmp"
PEOPLE_DIRECTORY_EXPANSION_X5 = "people_directory_expansion_x5"
APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS = frozenset(
    {PEOPLE_DIRECTORY_EXPANSION_FMP, PEOPLE_DIRECTORY_EXPANSION_X5}
)

PEOPLE_DOCUMENTS_PERSON_SCOPE_FMP = "people_documents_person_scope_fmp"
PEOPLE_DOCUMENTS_PERSON_SCOPE_X5 = "people_documents_person_scope_x5"
APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS = frozenset(
    {PEOPLE_DOCUMENTS_PERSON_SCOPE_FMP, PEOPLE_DOCUMENTS_PERSON_SCOPE_X5}
)

PEOPLE_HIRE_PACKETS_FMP = "people_hire_packets_fmp"
PEOPLE_HIRE_PACKETS_X5 = "people_hire_packets_x5"
APPROVED_PEOPLE_HIRE_PACKETS_HEADS = frozenset(
    {PEOPLE_HIRE_PACKETS_FMP, PEOPLE_HIRE_PACKETS_X5}
)

PEOPLE_DOCUMENT_UPLOAD_TOKENS_FMP = "people_document_upload_tokens_fmp"
PEOPLE_DOCUMENT_UPLOAD_TOKENS_X5 = "people_document_upload_tokens_x5"
APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS = frozenset(
    {PEOPLE_DOCUMENT_UPLOAD_TOKENS_FMP, PEOPLE_DOCUMENT_UPLOAD_TOKENS_X5}
)

DROP_PERSON_APPLICATIONS_CONTACT_FMP = "drop_person_applications_contact_columns_fmp"
DROP_PERSON_APPLICATIONS_CONTACT_X5 = "drop_person_applications_contact_columns_x5"
APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS = frozenset(
    {DROP_PERSON_APPLICATIONS_CONTACT_FMP, DROP_PERSON_APPLICATIONS_CONTACT_X5}
)

PERSON_APPLICATION_TAX_PII_FMP = "person_application_tax_pii_fmp"
PERSON_APPLICATION_TAX_PII_X5 = "person_application_tax_pii_x5"
APPROVED_PERSON_APPLICATION_TAX_PII_HEADS = frozenset(
    {PERSON_APPLICATION_TAX_PII_FMP, PERSON_APPLICATION_TAX_PII_X5}
)

PEOPLE_EMPLOYEE_NUMBER_FMP = "people_employee_number_fmp"
PEOPLE_EMPLOYEE_NUMBER_X5 = "people_employee_number_x5"
APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS = frozenset(
    {PEOPLE_EMPLOYEE_NUMBER_FMP, PEOPLE_EMPLOYEE_NUMBER_X5}
)

MERGE_TENANT_WORKSPACE_INTO_USERS_FMP = "merge_tenant_workspace_into_users_fmp"
MERGE_TENANT_WORKSPACE_INTO_USERS_X5 = "merge_tenant_workspace_into_users_x5"
APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS = frozenset(
    {MERGE_TENANT_WORKSPACE_INTO_USERS_FMP, MERGE_TENANT_WORKSPACE_INTO_USERS_X5}
)

PERSON_CREDENTIALS_FMP = "person_credentials_fmp"
PERSON_CREDENTIALS_X5 = "person_credentials_x5"
APPROVED_PERSON_CREDENTIALS_HEADS = frozenset({PERSON_CREDENTIALS_FMP, PERSON_CREDENTIALS_X5})

DROP_PEOPLE_LICENCE_COLUMNS_FMP = "drop_people_licence_columns_fmp"
DROP_PEOPLE_LICENCE_COLUMNS_X5 = "drop_people_licence_columns_x5"
APPROVED_DROP_PEOPLE_LICENCE_COLUMNS_HEADS = frozenset(
    {DROP_PEOPLE_LICENCE_COLUMNS_FMP, DROP_PEOPLE_LICENCE_COLUMNS_X5}
)

PEOPLE_USER_ID_FMP = "people_user_id_fmp"
PEOPLE_USER_ID_X5 = "people_user_id_x5"
APPROVED_PEOPLE_USER_ID_HEADS = frozenset({PEOPLE_USER_ID_FMP, PEOPLE_USER_ID_X5})

POD_X5 = "i14_load_pod_evidence_x5"
POD_DW1 = "i14_load_pod_evidence"
APPROVED_POD_TARGETS = frozenset({POD_X5, POD_DW1})

FMP02 = "fmp02_fmp_tenant_scope"
X5 = "x5y6z7a8b9c0"
DW1C = "dw1c_composite_fk_set_null_optional_columns"
DW1D = "dw1d_load_commercial_evidence_retention_varchar32"


class RevisionPlanError(Exception):
    pass


def upgrade_plan(script: ScriptDirectory, current: str | None, target: str) -> list[str]:
    """Revisions Alembic would run to move `current` to `target`, oldest first.

    `current` None means base (empty alembic_version).
    """
    if target in {"head", "heads"}:
        raise RevisionPlanError("refusing upgrade head while tenant branches are split")
    lower = current or "base"
    try:
        pending = list(script.iterate_revisions(target, lower))
    except Exception as exc:
        raise RevisionPlanError(f"cannot plan {lower} -> {target}: {exc}") from exc
    return [rev.revision for rev in reversed(pending)]


def assert_ln01_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Reject any plan that runs both ln01 sibling revisions."""
    if target not in APPROVED_SPLIT_HEADS:
        return
    ln_steps = [rev for rev in plan if rev in APPROVED_SPLIT_HEADS]
    if len(ln_steps) > 1:
        raise RevisionPlanError(
            "plan runs both load-number period revisions "
            f"({', '.join(ln_steps)}); refusing duplicate CREATE TABLE"
        )
    if target == LN01_X5 and LN01_FMP in plan:
        raise RevisionPlanError("x5 ln01 target plan includes the FMP ln01 revision")
    if target == LN01_FMP and LN01_X5 in plan:
        raise RevisionPlanError("FMP ln01 target plan includes the x5 ln01 revision")
    if current in APPROVED_SPLIT_HEADS and plan:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second ln01 revision"
        )


def assert_eq01_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both EQ01 sibling migrations (both create the same tables)."""
    if target not in APPROVED_EQ01_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_EQ01_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "EQ01 plan must install exactly its own branch-specific revision"
        )
    other = EQ01_X5 if target == EQ01_FMP else EQ01_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing EQ01 sibling cross-branch migration")


def assert_pod_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Reject any plan that runs both POD revisions or the wrong branch."""
    if target not in APPROVED_POD_TARGETS:
        return
    pod_steps = [rev for rev in plan if rev in APPROVED_POD_TARGETS]
    if len(pod_steps) > 1:
        raise RevisionPlanError(
            "plan runs both POD revisions "
            f"({', '.join(pod_steps)}); refusing duplicate CREATE TABLE"
        )
    if target == POD_X5 and POD_DW1 in plan:
        raise RevisionPlanError("x5 POD target plan includes the DW-1 POD revision")
    if target == POD_DW1 and POD_X5 in plan:
        raise RevisionPlanError("DW-1 POD target plan includes the x5 POD revision")
    if current in APPROVED_POD_TARGETS and plan:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second POD revision"
        )
    if target == POD_X5 and current not in {None, X5} and DW1C in _ancestor_ids(plan, current):
        raise RevisionPlanError("refusing x5 POD revision on a DW-1 lineage database")


def _ancestor_ids(plan: list[str], current: str | None) -> set[str]:
    ids = set(plan)
    if current:
        ids.add(current)
    return ids


def ancestor_revisions(script: ScriptDirectory, revision: str) -> set[str]:
    found: set[str] = set()
    pending = [revision]
    while pending:
        rev_id = pending.pop()
        if not rev_id or rev_id in found:
            continue
        found.add(rev_id)
        try:
            rev = script.get_revision(rev_id)
        except Exception as exc:
            raise RevisionPlanError(f"unknown revision {rev_id}") from exc
        if rev is None:
            raise RevisionPlanError(f"unknown revision {rev_id}")
        pending.extend(rev._normalized_down_revisions)
    return found


def on_dw1_line(script: ScriptDirectory, current: str) -> bool:
    return any(
        rev == DW1C or rev.startswith("dw0") or rev.startswith("dw1")
        for rev in ancestor_revisions(script, current)
    )


def on_fmp_line(script: ScriptDirectory, current: str) -> bool:
    return FMP02 in ancestor_revisions(script, current) or current == FMP02


def pod_dw1_direct_parent(script: ScriptDirectory) -> str:
    rev = script.get_revision(POD_DW1)
    if rev is None:
        raise RevisionPlanError(f"unknown revision {POD_DW1}")
    parent = rev.down_revision
    if isinstance(parent, (list, tuple)):
        if len(parent) != 1:
            raise RevisionPlanError("unexpected merge parent for DW-1 POD revision")
        parent = parent[0]
    if not parent:
        raise RevisionPlanError("DW-1 POD revision has no down_revision")
    return str(parent)


def assert_f02_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both F02 sibling migrations (same column DDL)."""
    if target not in APPROVED_F02_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_F02_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "F02 plan must install exactly its own branch-specific revision"
        )
    other = F02_X5 if target == F02_FMP else F02_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing F02 sibling cross-branch migration")


def assert_cp3_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both CP3 sibling migrations (same column DDL)."""
    if target not in APPROVED_CP3_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_CP3_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "CP3 plan must install exactly its own branch-specific revision"
        )
    other = CP3_X5 if target == CP3_FMP else CP3_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing CP3 sibling cross-branch migration")


def assert_rbac_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both RBAC sibling migrations (same DDL)."""
    if target not in APPROVED_RBAC_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_RBAC_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "RBAC plan must install exactly its own branch-specific revision"
        )
    other = RBAC_X5 if target == RBAC_FMP else RBAC_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing RBAC sibling cross-branch migration")


def assert_people_lifecycle_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both People lifecycle sibling migrations (same DDL)."""
    if target not in APPROVED_PEOPLE_LIFECYCLE_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_LIFECYCLE_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "People lifecycle plan must install exactly its own branch-specific revision"
        )
    other = PEOPLE_LIFECYCLE_X5 if target == PEOPLE_LIFECYCLE_FMP else PEOPLE_LIFECYCLE_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing People lifecycle sibling cross-branch migration")


def assert_drop_dos_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both drop driver_onboarding_submissions sibling migrations."""
    if target not in APPROVED_DROP_DOS_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_DROP_DOS_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "drop_driver_onboarding_submissions plan must install exactly its own branch revision"
        )
    other = DROP_DOS_X5 if target == DROP_DOS_FMP else DROP_DOS_FMP
    if other in plan or current == other:
        raise RevisionPlanError(
            "refusing drop_driver_onboarding_submissions sibling cross-branch migration"
        )


def assert_drop_drivers_contact_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both drop drivers contact sibling migrations (D1)."""
    if target not in APPROVED_DROP_DRIVERS_CONTACT_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_DROP_DRIVERS_CONTACT_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "drop_drivers_contact_columns plan must install exactly its own branch revision"
        )
    other = DROP_DRIVERS_CONTACT_X5 if target == DROP_DRIVERS_CONTACT_FMP else DROP_DRIVERS_CONTACT_FMP
    if other in plan or current == other:
        raise RevisionPlanError(
            "refusing drop_drivers_contact_columns sibling cross-branch migration"
        )


def assert_people_email_unique_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both people_email_unique sibling migrations."""
    if target not in APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_email_unique plan must install exactly its own branch revision"
        )
    other = PEOPLE_EMAIL_UNIQUE_X5 if target == PEOPLE_EMAIL_UNIQUE_FMP else PEOPLE_EMAIL_UNIQUE_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_email_unique sibling cross-branch migration")


def assert_people_directory_scalar_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both people_directory_scalar_columns sibling migrations."""
    if target not in APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_directory_scalar_columns plan must install exactly its own branch revision"
        )
    other = PEOPLE_DIRECTORY_SCALAR_X5 if target == PEOPLE_DIRECTORY_SCALAR_FMP else PEOPLE_DIRECTORY_SCALAR_FMP
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_directory_scalar_columns sibling cross-branch migration")


def assert_people_directory_expansion_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both people_directory_expansion sibling migrations."""
    if target not in APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_directory_expansion plan must install exactly its own branch revision"
        )
    other = (
        PEOPLE_DIRECTORY_EXPANSION_X5
        if target == PEOPLE_DIRECTORY_EXPANSION_FMP
        else PEOPLE_DIRECTORY_EXPANSION_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_directory_expansion sibling cross-branch migration")


def assert_people_document_upload_tokens_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    if target not in APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_document_upload_tokens plan must install exactly its own branch revision"
        )
    other = (
        PEOPLE_DOCUMENT_UPLOAD_TOKENS_X5
        if target == PEOPLE_DOCUMENT_UPLOAD_TOKENS_FMP
        else PEOPLE_DOCUMENT_UPLOAD_TOKENS_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_document_upload_tokens sibling cross-branch migration")


def assert_merge_tenant_workspace_into_users_plan_safe(
    plan: list[str], *, current: str | None, target: str
) -> None:
    if target not in APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "merge_tenant_workspace_into_users plan must install exactly its own branch revision"
        )
    other = (
        MERGE_TENANT_WORKSPACE_INTO_USERS_X5
        if target == MERGE_TENANT_WORKSPACE_INTO_USERS_FMP
        else MERGE_TENANT_WORKSPACE_INTO_USERS_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError(
            "refusing merge_tenant_workspace_into_users sibling cross-branch migration"
        )


def assert_person_application_tax_pii_plan_safe(
    plan: list[str], *, current: str | None, target: str
) -> None:
    if target not in APPROVED_PERSON_APPLICATION_TAX_PII_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PERSON_APPLICATION_TAX_PII_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "person_application_tax_pii plan must install exactly its own branch revision"
        )
    other = (
        PERSON_APPLICATION_TAX_PII_X5
        if target == PERSON_APPLICATION_TAX_PII_FMP
        else PERSON_APPLICATION_TAX_PII_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing person_application_tax_pii sibling cross-branch migration")


def assert_people_employee_number_plan_safe(
    plan: list[str], *, current: str | None, target: str
) -> None:
    if target not in APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_employee_number plan must install exactly its own branch revision"
        )
    other = (
        PEOPLE_EMPLOYEE_NUMBER_X5
        if target == PEOPLE_EMPLOYEE_NUMBER_FMP
        else PEOPLE_EMPLOYEE_NUMBER_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_employee_number sibling cross-branch migration")


def assert_drop_person_applications_contact_plan_safe(
    plan: list[str], *, current: str | None, target: str
) -> None:
    if target not in APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "drop_person_applications_contact plan must install exactly its own branch revision"
        )
    other = (
        DROP_PERSON_APPLICATIONS_CONTACT_X5
        if target == DROP_PERSON_APPLICATIONS_CONTACT_FMP
        else DROP_PERSON_APPLICATIONS_CONTACT_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing drop_person_applications_contact sibling cross-branch migration")


def assert_people_hire_packets_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both people_hire_packets sibling migrations."""
    if target not in APPROVED_PEOPLE_HIRE_PACKETS_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_HIRE_PACKETS_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_hire_packets plan must install exactly its own branch revision"
        )
    other = (
        PEOPLE_HIRE_PACKETS_X5 if target == PEOPLE_HIRE_PACKETS_FMP else PEOPLE_HIRE_PACKETS_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_hire_packets sibling cross-branch migration")


def assert_people_documents_person_scope_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both people_documents_person_scope sibling migrations."""
    if target not in APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "people_documents_person_scope plan must install exactly its own branch revision"
        )
    other = (
        PEOPLE_DOCUMENTS_PERSON_SCOPE_X5
        if target == PEOPLE_DOCUMENTS_PERSON_SCOPE_FMP
        else PEOPLE_DOCUMENTS_PERSON_SCOPE_FMP
    )
    if other in plan or current == other:
        raise RevisionPlanError("refusing people_documents_person_scope sibling cross-branch migration")


def assert_drop_drivers_license_plan_safe(plan: list[str], *, current: str | None, target: str) -> None:
    """Never install both drop_drivers_license_columns sibling migrations (D2)."""
    if target not in APPROVED_DROP_DRIVERS_LICENSE_HEADS:
        return
    steps = [rev for rev in plan if rev in APPROVED_DROP_DRIVERS_LICENSE_HEADS]
    if len(steps) != 1 or steps[0] != target or plan[-1] != target:
        raise RevisionPlanError(
            "drop_drivers_license_columns plan must install exactly its own branch revision"
        )
    other = DROP_DRIVERS_LICENSE_X5 if target == DROP_DRIVERS_LICENSE_FMP else DROP_DRIVERS_LICENSE_FMP
    if other in plan or current == other:
        raise RevisionPlanError(
            "refusing drop_drivers_license_columns sibling cross-branch migration"
        )


def approved_heads_are_split(script: ScriptDirectory) -> bool:
    """Recognize the reviewed two-head migration layouts. upgrade head stays refused."""
    heads = set(script.get_heads())
    return heads in (
        APPROVED_SPLIT_HEADS,
        APPROVED_EQ01_HEADS,
        APPROVED_F02_HEADS,
        APPROVED_CP3_HEADS,
        APPROVED_RBAC_HEADS,
        APPROVED_PEOPLE_LIFECYCLE_HEADS,
        APPROVED_DROP_DOS_HEADS,
        APPROVED_DROP_DRIVERS_CONTACT_HEADS,
        APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS,
        APPROVED_DROP_DRIVERS_LICENSE_HEADS,
    )


def approved_f02_heads_are_split(script: ScriptDirectory) -> bool:
    return set(script.get_heads()) == APPROVED_F02_HEADS


def approved_eq01_heads_are_split(script: ScriptDirectory) -> bool:
    return set(script.get_heads()) == APPROVED_EQ01_HEADS


def migration_target_for_request(
    script: ScriptDirectory,
    current: str | None,
    requested: str | None,
) -> str:
    """Resolve a pinned tenant target; never silently choose a split-graph head."""
    heads = set(script.get_heads())
    if requested in {None, "", "head", "heads"}:
        if approved_heads_are_split(script):
            raise RevisionPlanError("refusing upgrade head while tenant branches are split")
        if len(heads) != 1:
            raise RevisionPlanError(f"unexpected tenant heads: {sorted(heads)}")
        return "head"

    if current == requested:
        return requested

    if heads == APPROVED_DROP_DRIVERS_LICENSE_HEADS:
        allowed = APPROVED_DROP_DRIVERS_LICENSE_HEADS
    elif heads == APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS:
        allowed = APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS
    elif heads == APPROVED_DROP_DRIVERS_CONTACT_HEADS:
        allowed = APPROVED_DROP_DRIVERS_CONTACT_HEADS
    elif heads == APPROVED_PEOPLE_LIFECYCLE_HEADS:
        allowed = (
            APPROVED_PEOPLE_LIFECYCLE_HEADS
            | APPROVED_DROP_DOS_HEADS
            | APPROVED_DROP_DRIVERS_CONTACT_HEADS
        )
    elif heads == APPROVED_RBAC_HEADS:
        # Next sibling pair after RBAC foundation.
        allowed = APPROVED_PEOPLE_LIFECYCLE_HEADS | APPROVED_RBAC_HEADS
    elif heads == APPROVED_CP3_HEADS:
        allowed = APPROVED_CP3_HEADS
    elif heads == APPROVED_F02_HEADS:
        allowed = APPROVED_F02_HEADS | APPROVED_EQ01_HEADS
    elif heads == APPROVED_EQ01_HEADS:
        allowed = APPROVED_EQ01_HEADS
    elif heads == APPROVED_SPLIT_HEADS:
        allowed = APPROVED_SPLIT_HEADS
    elif len(heads) == 1:
        # Preserve the original single-head behavior: an explicitly pinned
        # historical revision is permitted only if its upgrade plan is safe.
        allowed = None
    else:
        raise RevisionPlanError(f"unexpected tenant heads: {sorted(heads)}")

    if allowed is not None and requested not in allowed:
        raise RevisionPlanError(
            f"target must be one of {sorted(allowed)} for current migration heads; got {requested!r}"
        )
    if current != requested:
        assert_target_matches_history(script, current, requested)
    return requested


def fuel_test_migrate_target(script: ScriptDirectory, current: str | None) -> str:
    """Pinned Fuel integration DB target: keep branch isolation, never use head."""
    heads = set(script.get_heads())
    if heads == APPROVED_F02_HEADS:
        if current in APPROVED_F02_HEADS:
            return current
        if current is not None and on_fmp_line(script, current):
            target = F02_FMP
        elif current is not None and on_dw1_line(script, current):
            target = POD_DW1
        else:
            target = F02_X5
    elif heads == APPROVED_EQ01_HEADS:
        if current in APPROVED_EQ01_HEADS:
            return current
        if current is not None and on_fmp_line(script, current):
            target = EQ01_FMP
        elif current is not None and on_dw1_line(script, current):
            # Historical DW-1 tenants are deliberately only brought to POD.
            # EQ01-FMP must not be inferred merely from a DW-1 ancestor.
            target = POD_DW1
        else:
            target = EQ01_X5
    elif heads == APPROVED_SPLIT_HEADS:
        if current in APPROVED_SPLIT_HEADS:
            return current
        if current is not None and on_fmp_line(script, current):
            target = LN01_FMP
        elif current is not None and on_dw1_line(script, current):
            target = POD_DW1
        else:
            target = LN01_X5
    elif len(heads) == 1:
        target = next(iter(heads))
    else:
        raise RevisionPlanError(f"unexpected tenant heads: {sorted(heads)}")

    if current == target:
        return target
    assert_target_matches_history(script, current, target)
    return target


def assert_target_matches_history(script: ScriptDirectory, current: str | None, target: str) -> list[str]:
    """Return the upgrade plan or raise RevisionPlanError."""
    if current in APPROVED_CP3_HEADS and target in APPROVED_CP3_HEADS and current != target:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second CP3 revision"
        )
    if target in APPROVED_CP3_HEADS and current == target:
        return []
    if target == CP3_FMP:
        if current is None or not on_fmp_line(script, current):
            raise RevisionPlanError(
                f"{CP3_FMP} requires established FMP lineage; current is {current}"
            )
    if target == CP3_X5:
        if current is not None and current != X5 and POD_X5 not in ancestor_revisions(
            script, current
        ):
            raise RevisionPlanError(
                f"{CP3_X5} requires x5/POD-x5 lineage; current is {current}"
            )

    if current in APPROVED_F02_HEADS and target in APPROVED_F02_HEADS and current != target:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second F02 revision"
        )
    if target in APPROVED_F02_HEADS and current == target:
        return []
    if target == F02_FMP:
        if current is None or not on_fmp_line(script, current):
            raise RevisionPlanError(
                f"{F02_FMP} requires established FMP lineage; current is {current}"
            )
    if target == F02_X5:
        if current is not None and current != X5 and POD_X5 not in ancestor_revisions(script, current):
            raise RevisionPlanError(
                f"{F02_X5} requires x5/POD-x5 lineage; current is {current}"
            )

    if current in APPROVED_EQ01_HEADS and target in APPROVED_EQ01_HEADS and current != target:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second EQ01 revision"
        )
    if target in APPROVED_EQ01_HEADS and current == target:
        return []
    if target == EQ01_FMP:
        if current is None or not on_fmp_line(script, current):
            raise RevisionPlanError(
                f"{EQ01_FMP} requires established FMP lineage; current is {current}"
            )
    if target == EQ01_X5:
        if current is not None and current != X5 and POD_X5 not in ancestor_revisions(script, current):
            raise RevisionPlanError(
                f"{EQ01_X5} requires x5/POD-x5 lineage; current is {current}"
            )

    if current in APPROVED_SPLIT_HEADS and target in APPROVED_SPLIT_HEADS:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second ln01 revision"
        )
    if current in APPROVED_POD_TARGETS and target in APPROVED_POD_TARGETS:
        raise RevisionPlanError(
            f"database is already at {current}; refusing a second POD revision"
        )

    if target == LN01_X5 and current not in {None, X5, POD_X5}:
        if not (current == POD_X5 or ancestor_revisions(script, current) >= {POD_X5}):
            raise RevisionPlanError(
                f"{LN01_X5} is only for x5/POD-x5 lineage; current is {current}"
            )
    if target == LN01_FMP and current not in {None, FMP02}:
        if current != FMP02 and not on_fmp_line(script, current):
            raise RevisionPlanError(
                f"{LN01_FMP} requires FMP lineage (via {FMP02}); current is {current}"
            )

    if target == POD_X5 and current not in {None, X5}:
        raise RevisionPlanError(
            f"i14_load_pod_evidence_x5 is only for base or {X5}; current is {current}"
        )

    plan = upgrade_plan(script, current, target)

    if target == LN01_X5 and any(
        rev.startswith("dw0") or rev.startswith("dw1") or rev == POD_DW1 or rev == LN01_FMP
        for rev in plan
    ):
        raise RevisionPlanError("x5 ln01 plan would apply FMP/DW-1 revisions")
    if target == LN01_FMP and any(
        rev.startswith("dw0")
        or rev.startswith("dw1")
        or rev in {POD_DW1, POD_X5, LN01_X5}
        for rev in plan
    ):
        raise RevisionPlanError("FMP ln01 plan includes the x5 or DW-1 branch")

    if target == POD_X5 and any(
        rev.startswith("dw0") or rev.startswith("dw1") or rev == POD_DW1 for rev in plan
    ):
        raise RevisionPlanError("x5 POD plan would apply DW-1 revisions")
    if target == POD_DW1:
        parent = pod_dw1_direct_parent(script)
        if POD_X5 in plan:
            raise RevisionPlanError("DW-1 POD plan includes the x5 POD revision")
        if plan.count(POD_DW1) != 1:
            raise RevisionPlanError(f"DW-1 POD plan must apply {POD_DW1} exactly once; got {plan}")
        if current == parent:
            if plan != [POD_DW1]:
                raise RevisionPlanError(
                    "DW-1 POD plan would re-apply DW-1 revisions from the direct parent"
                )
        elif current is None or not on_dw1_line(script, current):
            raise RevisionPlanError(
                f"i14_load_pod_evidence requires DW-1 lineage (parent {parent}); current is {current}"
            )
        if plan[-1] != POD_DW1:
            raise RevisionPlanError(f"DW-1 POD plan must end at {POD_DW1}; got {plan}")

    if target in APPROVED_POD_TARGETS:
        assert_pod_plan_safe(plan, current=current, target=target)
    if target in APPROVED_EQ01_HEADS:
        # Also forbid replaying either POD/ln01 branch's duplicate DDL.
        if target == EQ01_FMP and any(rev in {POD_X5, LN01_X5, EQ01_X5} for rev in plan):
            raise RevisionPlanError("FMP EQ01 plan crosses into the x5 branch")
        if target == EQ01_X5 and any(
            rev == POD_DW1 or rev == LN01_FMP or rev == EQ01_FMP
            or rev == FMP02 or rev.startswith("dw0") or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError("x5 EQ01 plan crosses into the FMP/DW-1 branch")
        assert_eq01_plan_safe(plan, current=current, target=target)
    if target in APPROVED_F02_HEADS:
        if target == F02_FMP and any(
            rev in {POD_X5, LN01_X5, EQ01_X5, F02_X5} for rev in plan
        ):
            raise RevisionPlanError("FMP F02 plan crosses into the x5 branch")
        if target == F02_X5 and any(
            rev == POD_DW1 or rev == LN01_FMP or rev == EQ01_FMP or rev == F02_FMP
            or rev == FMP02 or rev.startswith("dw0") or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError("x5 F02 plan crosses into the FMP/DW-1 branch")
        assert_f02_plan_safe(plan, current=current, target=target)
    if target in APPROVED_CP3_HEADS:
        if target == CP3_FMP and any(
            rev in {POD_X5, LN01_X5, EQ01_X5, F02_X5, CP3_X5} for rev in plan
        ):
            raise RevisionPlanError("FMP CP3 plan crosses into the x5 branch")
        if target == CP3_X5 and any(
            rev == POD_DW1 or rev == LN01_FMP or rev == EQ01_FMP or rev == F02_FMP
            or rev == FMP02 or rev.startswith("dw0") or rev.startswith("dw1")
            or rev == CP3_FMP or rev == "f03_custody_event_corrections"
            for rev in plan
        ):
            raise RevisionPlanError("x5 CP3 plan crosses into the FMP/DW-1 branch")
        assert_cp3_plan_safe(plan, current=current, target=target)
    if target in APPROVED_RBAC_HEADS:
        if target == RBAC_FMP and any(rev in {RBAC_X5, PEOPLE_LIFECYCLE_X5} for rev in plan):
            raise RevisionPlanError("FMP RBAC plan crosses into the x5 branch")
        if target == RBAC_X5 and any(
            rev == RBAC_FMP or rev == PEOPLE_LIFECYCLE_FMP or rev == FMP02
            or rev.startswith("dw0") or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError("x5 RBAC plan crosses into the FMP/DW-1 branch")
        assert_rbac_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_LIFECYCLE_HEADS:
        if current in APPROVED_PEOPLE_LIFECYCLE_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second People lifecycle revision"
            )
        if target == PEOPLE_LIFECYCLE_FMP and any(
            rev in {PEOPLE_LIFECYCLE_X5, RBAC_X5} for rev in plan
        ):
            raise RevisionPlanError("FMP People lifecycle plan crosses into the x5 branch")
        if target == PEOPLE_LIFECYCLE_X5 and any(
            rev == PEOPLE_LIFECYCLE_FMP or rev == RBAC_FMP or rev == FMP02
            or rev.startswith("dw0") or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError("x5 People lifecycle plan crosses into the FMP/DW-1 branch")
        assert_people_lifecycle_plan_safe(plan, current=current, target=target)
    if target in APPROVED_DROP_DOS_HEADS:
        if current in APPROVED_DROP_DOS_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second drop_driver_onboarding_submissions revision"
            )
        if target == DROP_DOS_FMP and any(
            rev in {DROP_DOS_X5, PEOPLE_LIFECYCLE_X5, RBAC_X5} for rev in plan
        ):
            raise RevisionPlanError(
                "FMP drop_driver_onboarding_submissions plan crosses into the x5 branch"
            )
        if target == DROP_DOS_X5 and any(
            rev == DROP_DOS_FMP or rev == PEOPLE_LIFECYCLE_FMP or rev == RBAC_FMP or rev == FMP02
            or rev.startswith("dw0") or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError(
                "x5 drop_driver_onboarding_submissions plan crosses into the FMP/DW-1 branch"
            )
        assert_drop_dos_plan_safe(plan, current=current, target=target)
    if target in APPROVED_DROP_DRIVERS_CONTACT_HEADS:
        if current in APPROVED_DROP_DRIVERS_CONTACT_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second drop_drivers_contact_columns revision"
            )
        if target == DROP_DRIVERS_CONTACT_FMP and any(
            rev in {DROP_DRIVERS_CONTACT_X5, DROP_DOS_X5, PEOPLE_LIFECYCLE_X5, RBAC_X5}
            for rev in plan
        ):
            raise RevisionPlanError(
                "FMP drop_drivers_contact_columns plan crosses into the x5 branch"
            )
        if target == DROP_DRIVERS_CONTACT_X5 and any(
            rev == DROP_DRIVERS_CONTACT_FMP
            or rev == DROP_DOS_FMP
            or rev == PEOPLE_LIFECYCLE_FMP
            or rev == RBAC_FMP
            or rev == FMP02
            or rev.startswith("dw0")
            or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError(
                "x5 drop_drivers_contact_columns plan crosses into the FMP/DW-1 branch"
            )
        assert_drop_drivers_contact_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS:
        if current in APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_email_unique revision"
            )
        if target == PEOPLE_EMAIL_UNIQUE_FMP and any(
            rev in {
                PEOPLE_EMAIL_UNIQUE_X5,
                DROP_DRIVERS_CONTACT_X5,
                DROP_DOS_X5,
                PEOPLE_LIFECYCLE_X5,
                RBAC_X5,
            }
            for rev in plan
        ):
            raise RevisionPlanError("FMP people_email_unique plan crosses into the x5 branch")
        if target == PEOPLE_EMAIL_UNIQUE_X5 and any(
            rev == PEOPLE_EMAIL_UNIQUE_FMP
            or rev == DROP_DRIVERS_CONTACT_FMP
            or rev == DROP_DOS_FMP
            or rev == PEOPLE_LIFECYCLE_FMP
            or rev == RBAC_FMP
            or rev == FMP02
            or rev.startswith("dw0")
            or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError("x5 people_email_unique plan crosses into the FMP/DW-1 branch")
        assert_people_email_unique_plan_safe(plan, current=current, target=target)
    if target in APPROVED_DROP_DRIVERS_LICENSE_HEADS:
        if current in APPROVED_DROP_DRIVERS_LICENSE_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second drop_drivers_license_columns revision"
            )
        if target == DROP_DRIVERS_LICENSE_FMP and any(
            rev in {
                DROP_DRIVERS_LICENSE_X5,
                PEOPLE_EMAIL_UNIQUE_X5,
                DROP_DRIVERS_CONTACT_X5,
                DROP_DOS_X5,
                PEOPLE_LIFECYCLE_X5,
                RBAC_X5,
            }
            for rev in plan
        ):
            raise RevisionPlanError(
                "FMP drop_drivers_license_columns plan crosses into the x5 branch"
            )
        if target == DROP_DRIVERS_LICENSE_X5 and any(
            rev == DROP_DRIVERS_LICENSE_FMP
            or rev == PEOPLE_EMAIL_UNIQUE_FMP
            or rev == DROP_DRIVERS_CONTACT_FMP
            or rev == DROP_DOS_FMP
            or rev == PEOPLE_LIFECYCLE_FMP
            or rev == RBAC_FMP
            or rev == FMP02
            or rev.startswith("dw0")
            or rev.startswith("dw1")
            for rev in plan
        ):
            raise RevisionPlanError(
                "x5 drop_drivers_license_columns plan crosses into the FMP/DW-1 branch"
            )
        assert_drop_drivers_license_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS:
        if current in APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_directory_scalar_columns revision"
            )
        if target == PEOPLE_DIRECTORY_SCALAR_FMP and PEOPLE_DIRECTORY_SCALAR_X5 in plan:
            raise RevisionPlanError(
                "FMP people_directory_scalar_columns plan crosses into the x5 branch"
            )
        if target == PEOPLE_DIRECTORY_SCALAR_X5 and PEOPLE_DIRECTORY_SCALAR_FMP in plan:
            raise RevisionPlanError(
                "x5 people_directory_scalar_columns plan crosses into the FMP/DW-1 branch"
            )
        assert_people_directory_scalar_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS:
        if current in APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_directory_expansion revision"
            )
        if target == PEOPLE_DIRECTORY_EXPANSION_FMP and PEOPLE_DIRECTORY_EXPANSION_X5 in plan:
            raise RevisionPlanError(
                "FMP people_directory_expansion plan crosses into the x5 branch"
            )
        if target == PEOPLE_DIRECTORY_EXPANSION_X5 and PEOPLE_DIRECTORY_EXPANSION_FMP in plan:
            raise RevisionPlanError(
                "x5 people_directory_expansion plan crosses into the FMP/DW-1 branch"
            )
        assert_people_directory_expansion_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS:
        if current in APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_documents_person_scope revision"
            )
        if target == PEOPLE_DOCUMENTS_PERSON_SCOPE_FMP and PEOPLE_DOCUMENTS_PERSON_SCOPE_X5 in plan:
            raise RevisionPlanError(
                "FMP people_documents_person_scope plan crosses into the x5 branch"
            )
        if target == PEOPLE_DOCUMENTS_PERSON_SCOPE_X5 and PEOPLE_DOCUMENTS_PERSON_SCOPE_FMP in plan:
            raise RevisionPlanError(
                "x5 people_documents_person_scope plan crosses into the FMP/DW-1 branch"
            )
        assert_people_documents_person_scope_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_HIRE_PACKETS_HEADS:
        if current in APPROVED_PEOPLE_HIRE_PACKETS_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_hire_packets revision"
            )
        if target == PEOPLE_HIRE_PACKETS_FMP and PEOPLE_HIRE_PACKETS_X5 in plan:
            raise RevisionPlanError("FMP people_hire_packets plan crosses into the x5 branch")
        if target == PEOPLE_HIRE_PACKETS_X5 and PEOPLE_HIRE_PACKETS_FMP in plan:
            raise RevisionPlanError("x5 people_hire_packets plan crosses into the FMP/DW-1 branch")
        assert_people_hire_packets_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS:
        if current in APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_document_upload_tokens revision"
            )
        if target == PEOPLE_DOCUMENT_UPLOAD_TOKENS_FMP and PEOPLE_DOCUMENT_UPLOAD_TOKENS_X5 in plan:
            raise RevisionPlanError("FMP people_document_upload_tokens plan crosses into the x5 branch")
        if target == PEOPLE_DOCUMENT_UPLOAD_TOKENS_X5 and PEOPLE_DOCUMENT_UPLOAD_TOKENS_FMP in plan:
            raise RevisionPlanError("x5 people_document_upload_tokens plan crosses into the FMP/DW-1 branch")
        assert_people_document_upload_tokens_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PERSON_APPLICATION_TAX_PII_HEADS:
        if current in APPROVED_PERSON_APPLICATION_TAX_PII_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second person_application_tax_pii revision"
            )
        if target == PERSON_APPLICATION_TAX_PII_FMP and PERSON_APPLICATION_TAX_PII_X5 in plan:
            raise RevisionPlanError("FMP person_application_tax_pii plan crosses into the x5 branch")
        if target == PERSON_APPLICATION_TAX_PII_X5 and PERSON_APPLICATION_TAX_PII_FMP in plan:
            raise RevisionPlanError("x5 person_application_tax_pii plan crosses into the FMP/DW-1 branch")
        assert_person_application_tax_pii_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS:
        if current in APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_employee_number revision"
            )
        if target == PEOPLE_EMPLOYEE_NUMBER_FMP and PEOPLE_EMPLOYEE_NUMBER_X5 in plan:
            raise RevisionPlanError("FMP people_employee_number plan crosses into the x5 branch")
        if target == PEOPLE_EMPLOYEE_NUMBER_X5 and PEOPLE_EMPLOYEE_NUMBER_FMP in plan:
            raise RevisionPlanError("x5 people_employee_number plan crosses into the FMP/DW-1 branch")
        assert_people_employee_number_plan_safe(plan, current=current, target=target)
    if target in APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS:
        if current in APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second drop_person_applications_contact revision"
            )
        if target == DROP_PERSON_APPLICATIONS_CONTACT_FMP and DROP_PERSON_APPLICATIONS_CONTACT_X5 in plan:
            raise RevisionPlanError(
                "FMP drop_person_applications_contact plan crosses into the x5 branch"
            )
        if target == DROP_PERSON_APPLICATIONS_CONTACT_X5 and DROP_PERSON_APPLICATIONS_CONTACT_FMP in plan:
            raise RevisionPlanError(
                "x5 drop_person_applications_contact plan crosses into the FMP/DW-1 branch"
            )
        assert_drop_person_applications_contact_plan_safe(plan, current=current, target=target)
    if target in APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS:
        if current in APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second merge_tenant_workspace_into_users revision"
            )
        if target == MERGE_TENANT_WORKSPACE_INTO_USERS_FMP and MERGE_TENANT_WORKSPACE_INTO_USERS_X5 in plan:
            raise RevisionPlanError(
                "FMP merge_tenant_workspace_into_users plan crosses into the x5 branch"
            )
        if target == MERGE_TENANT_WORKSPACE_INTO_USERS_X5 and MERGE_TENANT_WORKSPACE_INTO_USERS_FMP in plan:
            raise RevisionPlanError(
                "x5 merge_tenant_workspace_into_users plan crosses into the FMP/DW-1 branch"
            )
        assert_merge_tenant_workspace_into_users_plan_safe(plan, current=current, target=target)
    if target in APPROVED_PERSON_CREDENTIALS_HEADS:
        if current in APPROVED_PERSON_CREDENTIALS_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second person_credentials revision"
            )
        if target == PERSON_CREDENTIALS_FMP and PERSON_CREDENTIALS_X5 in plan:
            raise RevisionPlanError("FMP person_credentials plan crosses into the x5 branch")
        if target == PERSON_CREDENTIALS_X5 and PERSON_CREDENTIALS_FMP in plan:
            raise RevisionPlanError("x5 person_credentials plan crosses into the FMP/DW-1 branch")
    if target in APPROVED_DROP_PEOPLE_LICENCE_COLUMNS_HEADS:
        if current in APPROVED_DROP_PEOPLE_LICENCE_COLUMNS_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second drop_people_licence_columns revision"
            )
        if target == DROP_PEOPLE_LICENCE_COLUMNS_FMP and DROP_PEOPLE_LICENCE_COLUMNS_X5 in plan:
            raise RevisionPlanError("FMP drop_people_licence_columns plan crosses into the x5 branch")
        if target == DROP_PEOPLE_LICENCE_COLUMNS_X5 and DROP_PEOPLE_LICENCE_COLUMNS_FMP in plan:
            raise RevisionPlanError("x5 drop_people_licence_columns plan crosses into the FMP/DW-1 branch")
    if target in APPROVED_PEOPLE_USER_ID_HEADS:
        if current in APPROVED_PEOPLE_USER_ID_HEADS and current != target:
            raise RevisionPlanError(
                f"database is already at {current}; refusing a second people_user_id revision"
            )
        if target == PEOPLE_USER_ID_FMP and PEOPLE_USER_ID_X5 in plan:
            raise RevisionPlanError("FMP people_user_id plan crosses into the x5 branch")
        if target == PEOPLE_USER_ID_X5 and PEOPLE_USER_ID_FMP in plan:
            raise RevisionPlanError("x5 people_user_id plan crosses into the FMP/DW-1 branch")
    if target in APPROVED_SPLIT_HEADS:
        assert_ln01_plan_safe(plan, current=current, target=target)

    if target not in plan and current != target:
        raise RevisionPlanError(f"target {target} is not pending from {current}")
    return plan
