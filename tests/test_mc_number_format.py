import pytest

from app.schemas.signup import CompanySetupRequest


@pytest.mark.parametrize("mc", ["123456", "1234567", "47742263"])
def test_mc_number_accepts_6_to_8_digits(mc):
    assert CompanySetupRequest.mc_format(mc) == mc


@pytest.mark.parametrize("mc", ["12345", "123456789", "MC123456"])
def test_mc_number_rejects_other_lengths(mc):
    with pytest.raises(ValueError, match="MC must be 6–8 digits"):
        CompanySetupRequest.mc_format(mc)
