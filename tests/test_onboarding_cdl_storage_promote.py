"""Confirmed processed licence image lifecycle: rotate/confirm, durable promotion, People copy."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.storage import (
    get_durable_storage, get_staging_storage, reset_storage_backends_for_tests,
    serve_file,
)
from app.models.people_document_file import PeopleDocumentFile
from app.routers import application_onboarding as ro
from app.services.people_directory.approval import OnboardingDocumentPromotionError
from app.services.people_directory.documents import _license_people_copy_source, build_people_hire_packet_json, promote_people_documents_from_application


@pytest.fixture(autouse=True)
def reset_backends():
    reset_storage_backends_for_tests()
    yield
    reset_storage_backends_for_tests()


def write_staging(slug, key, body):
    path = get_staging_storage()._key_to_path(key, "applicant_dl", slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


@pytest.mark.asyncio
async def test_upload_rotate_confirm_promotes_only_confirmed_images(tmp_path: Path):
    slug = "demo"
    prefix = f"{slug}/applicant_dl/application/42/"
    raw, processed, rotated, back = (
        prefix + "raw.jpg", prefix + "processed.jpg",
        prefix + "rotated.jpg", prefix + "back.jpg",
    )
    with patch("app.core.storage.settings") as cfg:
        cfg.storage_provider = "local"
        cfg.local_storage_dir = str(tmp_path / "durable")
        cfg.staging_local_storage_dir = str(tmp_path / "staging")
        cfg.company_docs_dir = None
        (tmp_path / "durable").mkdir()
        (tmp_path / "staging").mkdir()
        for key, body in ((raw,b"RAW"), (processed,b"PREPROCESSED"), (back,b"CONFIRMED-BACK")):
            write_staging(slug, key, body)

        app = SimpleNamespace(
            id=42, tenant_id=1, application_type="DRIVER", email="driver@example.com",
            intake_payload={"files": {
                "CDL_FRONT": {
                    "storage_key": raw, "file_id": raw, "enh_file_id": processed,
                    "dl_preprocess_status": "PROCESSED", "original_filename": "front.jpg",
                },
                "CDL_FRONT_PROCESSED": {
                    "storage_key": processed, "file_id": processed, "enh_file_id": processed,
                },
                "CDL_BACK": {
                    "storage_key": back, "file_id": back, "enh_file_id": back,
                    "dl_preprocess_status": "PROCESSED", "dl_user_confirmed": True,
                    "original_filename": "back.jpg",
                },
            }},
        )
        db = MagicMock()
        db.commit, db.refresh, db.flush = AsyncMock(), AsyncMock(), AsyncMock()
        db.scalar = AsyncMock(return_value=None)
        added = []
        next_id = 9000
        def add(obj):
            nonlocal next_id
            added.append(obj)
            if hasattr(obj, "id") and obj.id is None:
                next_id += 1
                obj.id = next_id
        db.add = MagicMock(side_effect=add)

        async def rotate(intake, *, tenant_slug, application_id, doc_type, rotate_cw_deg):
            assert doc_type == "CDL_FRONT" and rotate_cw_deg == 90
            write_staging(slug, rotated, b"ROTATED-CONFIRMED")
            return ro._replace_processed_file_meta(
                intake, doc_type, storage_key=rotated,
                original_filename="rotated.jpg", rotate_cw_deg=90,
            )

        with (
            patch.object(ro, "_bake_manual_rotate_into_processed", side_effect=rotate),
            patch.object(ro, "_enqueue_dl_domain_events", new_callable=AsyncMock),
            patch.object(ro, "pdf417_enabled_for_doc_type", return_value=False),
            patch("app.services.domain_event_delivery.get_domain_event_dispatcher"),
        ):
            await ro._confirm_applicant_dl_side(
                db=db, app=app, tenant_slug=slug,
                doc_type="CDL_FRONT", rotate_cw_deg=90,
            )

        front = app.intake_payload["files"]["CDL_FRONT"]
        assert front["dl_user_confirmed"] is True
        assert front["storage_key"] == front["file_id"] == front["enh_file_id"] == rotated
        staging = get_staging_storage()
        assert not staging.exists(raw, "applicant_dl", slug)
        assert not staging.exists(processed, "applicant_dl", slug)
        assert staging.exists(rotated, "applicant_dl", slug)
        assert staging.exists(back, "applicant_dl", slug)
        files = app.intake_payload.get("files") or {}
        assert _license_people_copy_source(files, "CDL_FRONT") is not None
        assert _license_people_copy_source(files, "CDL_BACK") is not None

        person = SimpleNamespace(
            id=99, tax_id_last4=None, tax_id_type=None, tax_id_country=None,
            employment_history=[], personal_references=[], employee_number=None, employee_id=None,
        )
        with patch("app.services.people_directory.documents.write_people_patch_audit", new_callable=AsyncMock):
            promotion = await promote_people_documents_from_application(
                db, tenant_id=1, tenant_slug=slug, person=person, app=app, actor_user_id=1,
            )

        durable = get_durable_storage()
        assert durable.read_bytes(rotated, "applicant_dl", slug) == b"ROTATED-CONFIRMED"
        assert durable.read_bytes(back, "applicant_dl", slug) == b"CONFIRMED-BACK"
        assert not durable.exists(raw, "applicant_dl", slug)
        assert not durable.exists(processed, "applicant_dl", slug)
        people_files = [row for row in added if isinstance(row, PeopleDocumentFile)]
        assert len(people_files) == 2
        people_bodies = [durable.read_bytes(row.storage_key, "people_docs", slug) for row in people_files]
        assert sorted(people_bodies) == sorted([b"ROTATED-CONFIRMED", b"CONFIRMED-BACK"])
        packet = build_people_hire_packet_json(
            app, person, people_storage_by_doc_type=promotion["people_storage_by_doc_type"],
        )
        assert packet["intake"]["files"]["CDL_FRONT"]["storage_key"] == rotated
        assert packet["intake"]["files"]["CDL_FRONT_PROCESSED"]["storage_key"] == rotated
        preview = ro._dl_side_preview_file_id(app.intake_payload, "CDL_FRONT")
        assert preview == rotated
        assert serve_file(preview, "applicant_dl", slug).status_code == 200


@pytest.mark.asyncio
async def test_unconfirmed_license_side_is_not_optional():
    app = SimpleNamespace(
        id=42, tenant_id=1, application_type="DRIVER",
        intake_payload={"files": {"CDL_FRONT": {
            "storage_key":"x", "file_id":"x", "enh_file_id":"x",
            "dl_preprocess_status":"PROCESSED",
        }}},
    )
    with pytest.raises(OnboardingDocumentPromotionError) as error:
        await promote_people_documents_from_application(
            MagicMock(), tenant_id=1, tenant_slug="demo",
            person=SimpleNamespace(id=99), app=app, actor_user_id=1,
        )
    assert {e["doc_type"] for e in error.value.failures} >= {"CDL_FRONT","CDL_BACK"}
