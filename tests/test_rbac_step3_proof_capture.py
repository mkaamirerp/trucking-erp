"""One-shot capture of RBAC API payloads from disposable DB for UI proof fixtures."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.support.rbac_admin_api_world import (
    _headers,
    _token,
    admin_headers,
    rbac_api_seed,
    rbac_api_world,
)

pytestmark = pytest.mark.usefixtures("rbac_api_seed")

OUT = Path(__file__).resolve().parents[1] / "docs" / "mockups" / "rbac_step3_proof" / "fixtures"


@pytest.mark.skipif(os.environ.get("RBAC_STEP3_CAPTURE") != "1", reason="Set RBAC_STEP3_CAPTURE=1 to run")
def test_capture_rbac_step3_fixtures(rbac_api_world, rbac_api_seed):  # noqa: ARG001
    OUT.mkdir(parents=True, exist_ok=True)
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    empty = client.get("/api/v1/admin/rbac/matrix", headers=h)
    assert empty.status_code == 200
    (OUT / "matrix_empty.json").write_text(empty.text, encoding="utf-8")
    seed = client.post("/api/v1/admin/rbac/seed", headers=h)
    assert seed.status_code == 200
    matrix = client.get("/api/v1/admin/rbac/matrix", headers=h)
    assert matrix.status_code == 200
    (OUT / "matrix_populated.json").write_text(matrix.text, encoding="utf-8")
    audit = client.get("/api/v1/admin/rbac/audit?limit=100", headers=h)
    assert audit.status_code == 200
    (OUT / "audit.json").write_text(audit.text, encoding="utf-8")
    ids = rbac_api_world["ids"]
    nh = _headers(
        _token(ids["admin_norbac_id"], ids["norbac_id"], slug=rbac_api_world["norbac_slug"], roles=["TENANT_ADMIN"]),
        rbac_api_world["norbac_slug"],
    )
    not_installed = client.get("/api/v1/admin/rbac/matrix", headers=nh)
    assert not_installed.status_code == 503
    (OUT / "not_installed.json").write_text(not_installed.text, encoding="utf-8")
