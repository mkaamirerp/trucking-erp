"""EQ01 schema checkpoint: model contracts and DB uniqueness; no DB writes outside TEST- data."""

from __future__ import annotations



from app.models.equipment_attachment import (
    DriverEquipmentDefault, EquipmentCurrentAttachment,
)
from app.models.trailer import Trailer


def test_only_two_new_equipment_tables_and_tenant_composite_fk_contracts():
    defaults = DriverEquipmentDefault.__table__
    current = EquipmentCurrentAttachment.__table__
    assert defaults.primary_key.columns.keys() == ["tenant_id", "person_id"]
    assert current.primary_key.columns.keys() == ["tenant_id", "truck_id"]
    assert set(defaults.columns.keys()) == {
        "tenant_id", "person_id", "default_truck_id",
        "equipment_binding_mode", "created_at", "updated_at",
    }
    assert set(current.columns.keys()) == {
        "tenant_id", "truck_id", "person_id", "trailer_id",
        "confirmed_at", "updated_at", "version",
    }
    def fk_sets(table):
        return {
            tuple(sorted(column.key for column in fk.columns))
            for fk in table.foreign_key_constraints
        }
    assert fk_sets(defaults) == {
        ("person_id", "tenant_id"), ("default_truck_id", "tenant_id"),
    }
    assert fk_sets(current) == {
        ("tenant_id", "truck_id"), ("person_id", "tenant_id"),
        ("tenant_id", "trailer_id"),
    }


def test_database_uniqueness_prevents_one_driver_or_trailer_claimed_by_two_trucks():
    by_name = {index.name: index for index in EquipmentCurrentAttachment.__table__.indexes}
    for name in (
        "uq_equipment_current_tenant_person",
        "uq_equipment_current_tenant_trailer",
    ):
        assert by_name[name].unique is True
        assert len(by_name[name].columns) == 2
        assert by_name[name].dialect_options["postgresql"]["where"] is not None


def test_trailer_f02_placement_snapshot_columns_present():
    cols = set(Trailer.__table__.columns.keys())
    assert {
        "placement_confidence",
        "placement_terminal_id",
        "placement_confirmed_at",
        "placement_version",
    }.issubset(cols)

