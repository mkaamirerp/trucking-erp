"""Approve path: all applicant_dl intake keys promote to durable; staging cleanup after commit."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.storage import (
    StoredFile,
    applicant_blob_exists,
    delete_applicant_staging_blobs,
    get_durable_storage,
    get_staging_storage,
    read_applicant_bytes,
    reset_storage_backends_for_tests,
    serve_file,
)
from app.services.people_workspace import (
    _applicant_dl_blob_entries,
    promote_people_documents_from_application,
)
from app.routers.driver_onboarding import _dl_side_preview_file_id


@pytest.fixture(autouse=True)
def _reset_backends() -> None:
    reset_storage_backends_for_tests()
    yield
    reset_storage_backends_for_tests()


def _write_staging(tenant_slug: str, key: str, body: bytes) -> None:
    staging = get_staging_storage()
    path = staging._key_to_path(key, "applicant_dl", tenant_slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


def _durable_has(tenant_slug: str, key: str, body: bytes) -> bool:
    backend = get_durable_storage()
    if not backend.exists(key, "applicant_dl", tenant_slug):
        return False
    return backend.read_bytes(key, "applicant_dl", tenant_slug) == body


@pytest.mark.asyncio
async def test_cdl_front_and_processed_promoted_staging_cleared_after_commit(tmp_path: Path) -> None:
    tenant_slug = "demo"
    raw_key = f"{tenant_slug}/applicant_dl/application/42/raw-front.jpg"
    proc_key = f"{tenant_slug}/applicant_dl/application/42/processed-front.jpg"
    raw_body = b"RAW-UPLOAD"
    proc_body = b"PROCESSED-APPROVED"

    with patch("app.core.storage.settings") as mock:
        mock.storage_provider = "local"
        mock.local_storage_dir = str(tmp_path / "durable")
        mock.staging_local_storage_dir = str(tmp_path / "staging")
        mock.company_docs_dir = None
        (tmp_path / "durable").mkdir()
        (tmp_path / "staging").mkdir()

        _write_staging(tenant_slug, raw_key, raw_body)
        _write_staging(tenant_slug, proc_key, proc_body)

        intake = {
            "files": {
                "CDL_FRONT": {
                    "storage_key": raw_key,
                    "file_id": raw_key,
                    "enh_file_id": proc_key,
                    "original_filename": "front.jpg",
                    "dl_preprocess_status": "PROCESSED",
                },
                "CDL_FRONT_PROCESSED": {
                    "storage_key": proc_key,
                    "file_id": proc_key,
                    "enh_file_id": proc_key,
                    "original_filename": "front_processed.jpg",
                },
            }
        }
        assert len(_applicant_dl_blob_entries(intake)) == 2

        app = SimpleNamespace(
            id=42,
            tenant_id=1,
            intake_payload=intake,
        )
        person = SimpleNamespace(id=99)
        db = MagicMock()
        db.scalar = AsyncMock(return_value=None)
        _next_doc_id = 9000

        def _add(obj: object) -> None:
            nonlocal _next_doc_id
            if hasattr(obj, "id") and getattr(obj, "id", None) is None:
                _next_doc_id += 1
                obj.id = _next_doc_id

        db.add = MagicMock(side_effect=_add)
        db.flush = AsyncMock()
        db.delete = AsyncMock()

        async def _fake_copy(**kwargs: object) -> StoredFile:
            return StoredFile(
                storage_key=f"demo/people_docs/person/99/doc/1/{kwargs.get('filename_hint', 'f')}",
                original_filename=str(kwargs.get("filename_hint")),
                content_type="image/jpeg",
                file_size_bytes=10,
                sha256="a" * 64,
            )

        with (
            patch(
                "app.services.people_workspace.write_people_patch_audit",
                new_callable=AsyncMock,
            ),
            patch(
                "app.core.storage.copy_storage_blob_to_person_document",
                side_effect=_fake_copy,
            ),
        ):
            promo = await promote_people_documents_from_application(
                db,
                tenant_id=1,
                tenant_slug=tenant_slug,
                person=person,
                app=app,
                actor_user_id=1,
            )

        assert _durable_has(tenant_slug, raw_key, raw_body)
        assert _durable_has(tenant_slug, proc_key, proc_body)
        assert applicant_blob_exists(raw_key, "applicant_dl", tenant_slug)
        assert applicant_blob_exists(proc_key, "applicant_dl", tenant_slug)

        staging = get_staging_storage()
        assert staging.exists(raw_key, "applicant_dl", tenant_slug)
        assert staging.exists(proc_key, "applicant_dl", tenant_slug)

        preview_id = _dl_side_preview_file_id(app.intake_payload, "CDL_FRONT")
        assert preview_id == proc_key
        resp = serve_file(preview_id, "applicant_dl", tenant_slug)
        assert resp.status_code == 200

        cleanup = promo.get("staging_cleanup") or []
        assert len(cleanup) >= 2
        delete_applicant_staging_blobs(cleanup)
        assert not staging.exists(raw_key, "applicant_dl", tenant_slug)
        assert not staging.exists(proc_key, "applicant_dl", tenant_slug)
        assert read_applicant_bytes(proc_key, "applicant_dl", tenant_slug) == proc_body

        assert promo.get("created_ids")
