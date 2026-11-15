"""Fleet step 3b: permit VIN -> NHTSA confirmation. OCR and HTTP mocked; fabricated VINs only."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
from PIL import Image

from app.services import fleet_permit_vin as pv
from app.services.fleet_permit_reader import Word

VIN_A = "1M8GDM9AXKP042788"
VIN_B = "1AJ4C77AXDJ123456"
ROW = {"ErrorCode": "0", "ErrorText": "0 - ok", "ModelYear": "2019", "Make": "TESTMAKE", "Model": "X900"}


def _img(tmp_path):
    p = tmp_path / "s.png"
    Image.new("L", (400, 300), 255).save(p)
    return p


def _ocr(*vins):
    return lambda im, psm: [Word(v, 10, 10 + 40 * i, 200, 20) for i, v in enumerate(vins)]


def _client(by_vin: dict, default_exc=None):
    c = MagicMock()

    async def get(url, **kw):
        vin = url.rsplit("/", 1)[1]
        if default_exc:
            raise default_exc
        return httpx.Response(200, json={"Results": [by_vin.get(vin, {"Make": "", "ErrorCode": "1", "ErrorText": "1 - bad"})]},
                              request=httpx.Request("GET", url))

    c.get = get
    return c


def test_nhtsa_decides_between_two_ocr_candidates(tmp_path) -> None:
    res = asyncio.run(pv.read_vin_and_decode(_img(tmp_path), ocr=_ocr(VIN_A, VIN_B), client=_client({VIN_B: ROW})))
    assert res["vin"] == VIN_B and res["confirmed"] is True and res["decoded"]["suggestions"]["make"] == "Testmake"
    assert {c["vin"] for c in res["vin_candidates"]} == {VIN_A, VIN_B}


def test_only_vins_are_sent_to_nhtsa(tmp_path) -> None:
    urls = []
    c = MagicMock()

    async def get(url, **kw):
        urls.append((url, kw))
        return httpx.Response(200, json={"Results": [ROW]}, request=httpx.Request("GET", url))

    c.get = get
    asyncio.run(pv.read_vin_and_decode(_img(tmp_path), ocr=_ocr(VIN_A), client=c))
    assert len(urls) == 1 and urls[0][0].endswith("/" + VIN_A) and set(urls[0][1]) <= {"params", "timeout"}


def test_nothing_decodes_gives_no_vin_and_a_warning(tmp_path) -> None:
    res = asyncio.run(pv.read_vin_and_decode(_img(tmp_path), ocr=_ocr(VIN_A), client=_client({})))
    assert res["vin"] is None and res["confirmed"] is False and any("could not decode" in w for w in res["warnings"])
    assert [c["vin"] for c in res["vin_candidates"]] == [VIN_A]


def test_nhtsa_down_keeps_unconfirmed_candidates(tmp_path) -> None:
    res = asyncio.run(pv.read_vin_and_decode(_img(tmp_path), ocr=_ocr(VIN_A), client=_client({}, httpx.ConnectError("x"))))
    assert res["vin"] is None and res["vin_candidates"] and any("unavailable" in w for w in res["warnings"])


def test_no_candidates_makes_no_outbound_call(tmp_path) -> None:
    c = MagicMock()
    c.get = AsyncMock()
    res = asyncio.run(pv.read_vin_and_decode(_img(tmp_path), ocr=lambda im, psm: [Word("noise", 1, 1, 50, 20)], client=c))
    assert res["vin"] is None and res["vin_candidates"] == []
    c.get.assert_not_called()


def test_lookups_capped(tmp_path) -> None:
    many = ["11111111111111111", VIN_A, VIN_B, "1FUJGLDR5CLBP8834", "1HGBH41JXMN109186", "2HGES16575H123456"]
    c = MagicMock()
    c.get = AsyncMock(return_value=httpx.Response(200, json={"Results": [ROW]}, request=httpx.Request("GET", "https://x")))
    asyncio.run(pv.read_vin_and_decode(_img(tmp_path), ocr=_ocr(*many), client=c))
    assert c.get.await_count <= pv.MAX_LOOKUPS
