import pytest

from app.services.load_workspace_draft_mapper import DraftJsonMappingError, draft_json_to_load_create


def _draft(country: str) -> dict:
    return {"draftStops": [{"stop_type": "PICKUP", "sequence": 0, "city": "Toronto", "country": country}]}


@pytest.mark.parametrize("given,code", [("Canada", "CA"), ("USA", "US"), ("us", "US"), ("", None)])
def test_country_names_become_codes(given, code):
    assert draft_json_to_load_create(_draft(given)).stops[0].country == code


def test_unknown_country_is_a_field_error_not_a_crash():
    with pytest.raises(DraftJsonMappingError):
        draft_json_to_load_create(_draft("Atlantis"))
