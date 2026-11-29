"""Equipment context wiring for shared assignment policy."""

from app.services.equipment_assignment_policy import (
    PersonTruckLink,
    EquipmentContext,
    TruckTrailerLink,
    suggest_for_person,
)


def test_policy_wiring_example_boston_carry_trailer():
    ctx = EquipmentContext(
        current_person_trucks=(PersonTruckLink(1, 10),),
        hooked_trailers=(TruckTrailerLink(10, 20),),
    )
    s = suggest_for_person(1, ctx)
    assert s.person_id == 1
    assert s.truck_id == 10
    assert s.trailer_id == 20
