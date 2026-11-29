"""Applicant staging → durable promotion (onboarding approve path)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.storage import (
    APPLICANT_INTAKE_MODULES,
    LocalStorageBackend,
    applicant_blob_exists,
    promote_applicant_blob_to_durable,
    read_applicant_bytes,
    reset_storage_backends_for_tests,
)


@pytest.fixture(autouse=True)
def _reset_backends() -> None:
    reset_storage_backends_for_tests()
    yield
    reset_storage_backends_for_tests()


@pytest.mark.asyncio
async def test_promote_moves_staging_to_durable_local(tmp_path: Path) -> None:
    durable_root = tmp_path / "durable"
    staging_root = tmp_path / "staging"
    durable_root.mkdir()
    staging_root.mkdir()
    key = "demo/applicant_docs/application/9/w9.pdf"
    body = b"w9-payload"
    (staging_root / key).parent.mkdir(parents=True, exist_ok=True)
    (staging_root / key).write_bytes(body)

    with patch("app.core.storage.settings") as mock:
        mock.storage_provider = "local"
        mock.local_storage_dir = str(durable_root)
        mock.staging_local_storage_dir = str(staging_root)
        mock.company_docs_dir = None

        assert applicant_blob_exists(key, "applicant_docs", "demo")
        stored = await promote_applicant_blob_to_durable(
            storage_key=key,
            module="applicant_docs",
            tenant_slug="demo",
            filename_hint="w9.pdf",
            content_type="application/pdf",
        )
        assert stored.storage_key == key
        assert (durable_root / key).read_bytes() == body
        assert (staging_root / key).exists()
        assert read_applicant_bytes(key, "applicant_docs", "demo") == body
        from app.core.storage import delete_applicant_staging_blobs

        delete_applicant_staging_blobs([(key, "applicant_docs", "demo")])
        assert not (staging_root / key).exists()


def test_applicant_modules_frozen() -> None:
    assert "applicant_dl" in APPLICANT_INTAKE_MODULES
    assert "applicant_docs" in APPLICANT_INTAKE_MODULES


def test_legacy_durable_only_readable(tmp_path: Path) -> None:
    durable_root = tmp_path / "durable"
    staging_root = tmp_path / "staging"
    durable_root.mkdir()
    staging_root.mkdir()
    key = "demo/applicant_dl/application/3/front.jpg"
    body = b"legacy-bytes"
    (durable_root / key).parent.mkdir(parents=True, exist_ok=True)
    (durable_root / key).write_bytes(body)

    with patch("app.core.storage.settings") as mock:
        mock.storage_provider = "local"
        mock.local_storage_dir = str(durable_root)
        mock.staging_local_storage_dir = str(staging_root)
        mock.company_docs_dir = None

        assert applicant_blob_exists(key, "applicant_dl", "demo")
        assert read_applicant_bytes(key, "applicant_dl", "demo") == body
