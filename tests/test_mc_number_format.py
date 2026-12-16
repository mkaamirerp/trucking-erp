import pytest

from app.schemas.signup import CompanySetupRequest


@pytest.mark.parametrize("mc", ["123456", "1234567", "47742263"])
def test_mc_number_accepts_6_to_8_digits(mc):
    assert CompanySetupRequest.mc_format(mc) == mc


@pytest.mark.parametrize("mc", ["12345", "123456789", "MC123456"])
def test_mc_number_rejects_other_lengths(mc):
    with pytest.raises(ValueError, match="MC must be 6–8 digits"):
        CompanySetupRequest.mc_format(mc)


@pytest.mark.parametrize("cvor", ["197-668-807", "197668807"])
def test_cvor_accepts_dashed_and_plain_and_stores_digits(cvor):
    assert CompanySetupRequest.cvor_format(cvor) == "197668807"


@pytest.mark.parametrize("cvor", ["197-668-80", "19-7668-807", "1976688071"])
def test_cvor_rejects_other_shapes(cvor):
    with pytest.raises(ValueError, match="197-668-807"):
        CompanySetupRequest.cvor_format(cvor)
