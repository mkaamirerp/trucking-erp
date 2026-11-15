"""Task 14 checkpoint 1: ln01 revision and tenant_load_number_periods DDL (single tenant line)."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]

LN01_X5 = "ln01_load_number_periods_x5"
POD_X5 = "i14_load_pod_evidence_x5"
EQ01_X5 = "eq01_equipment_attachments_x5"


@pytest.fixture(scope="module")
def script() -> ScriptDirectory:
    cfg = Config(str(ROOT / "alembic_tenant.ini"))
    return ScriptDirectory.from_config(cfg)


def test_ln01_is_parent_of_eq01_on_the_single_line(script: ScriptDirectory) -> None:
    assert script.get_heads() == ["fr04_fleet_unit_history_normalize"]
    assert script.get_revision(EQ01_X5).down_revision == LN01_X5


def test_ln01_down_revision(script: ScriptDirectory) -> None:
    x5 = script.get_revision(LN01_X5)
    assert x5 is not None
    assert x5.down_revision == POD_X5
