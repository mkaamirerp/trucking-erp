"""Plan a tenant Alembic upgrade on the single tenant migration line.

Used by scripts/tenant_upgrade_revision.sh, run_tenant_migrations.py and run_fuel_pytest.sh.
Does not connect to a database.
"""

from __future__ import annotations

from alembic.script import ScriptDirectory


class RevisionPlanError(Exception):
    pass


def ancestor_revisions(script: ScriptDirectory, revision: str) -> set[str]:
    found: set[str] = set()
    pending = [revision]
    while pending:
        rev_id = pending.pop()
        if not rev_id or rev_id in found:
            continue
        found.add(rev_id)
        rev = _get_revision(script, rev_id)
        pending.extend(rev._normalized_down_revisions)
    return found


def _get_revision(script: ScriptDirectory, rev_id: str):
    try:
        rev = script.get_revision(rev_id)
    except Exception as exc:
        raise RevisionPlanError(f"unknown revision {rev_id}") from exc
    if rev is None or rev.revision != rev_id:
        raise RevisionPlanError(f"unknown revision {rev_id}")  # exact ids only; alembic would accept prefixes
    return rev


def _single_head(script: ScriptDirectory) -> str:
    heads = sorted(script.get_heads())
    if len(heads) != 1:
        raise RevisionPlanError(f"tenant graph must have exactly one head; found {heads}")
    return heads[0]


def upgrade_plan(script: ScriptDirectory, current: str | None, target: str) -> list[str]:
    """Revisions Alembic would run to move `current` to `target`, oldest first.

    `current` None means base (empty alembic_version). `head` resolves to the single head.
    """
    if target in {"head", "heads"}:
        target = _single_head(script)
    lower = current or "base"
    try:
        pending = list(script.iterate_revisions(target, lower))
    except Exception as exc:
        raise RevisionPlanError(f"cannot plan {lower} -> {target}: {exc}") from exc
    return [rev.revision for rev in reversed(pending)]


def assert_target_matches_history(script: ScriptDirectory, current: str | None, target: str) -> list[str]:
    """Return the upgrade plan, or raise if target is unknown or not ahead of current."""
    if target in {"head", "heads"}:
        target = _single_head(script)
    _get_revision(script, target)
    if current is not None:
        _get_revision(script, current)
        if current == target:
            return []
        if current not in ancestor_revisions(script, target):
            raise RevisionPlanError(
                f"{target} is not ahead of the database revision {current}; refusing"
            )
    return upgrade_plan(script, current, target)


def migration_target_for_request(
    script: ScriptDirectory,
    current: str | None,
    requested: str | None,
) -> str:
    """Resolve the target: no request or `head` means the single head; otherwise a validated revision."""
    _single_head(script)
    if requested in {None, "", "head", "heads"}:
        return "head"
    if current != requested:
        assert_target_matches_history(script, current, requested)
    return requested


def fuel_test_migrate_target(script: ScriptDirectory, current: str | None) -> str:
    """Pinned Fuel integration DB target: the single head."""
    head = _single_head(script)
    if current == head:
        return head
    assert_target_matches_history(script, current, head)
    return head
