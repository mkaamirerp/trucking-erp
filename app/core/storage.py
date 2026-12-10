"""Unified storage abstraction: local filesystem or S3.

All document storage goes through this module. No boto3 outside this file.
Key pattern: <tenant_slug>/<module>/<entity_type>/<entity_id>/<filename>
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import tempfile
import uuid
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterator, Literal

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.core.config import settings
from app.core.upload_gate import MAX_BYTES, UploadRejected, check_upload

PROJECT_ROOT = Path(__file__).resolve().parents[2]
STORAGE_ROOT = PROJECT_ROOT / "storage"
DEFAULT_LOCAL_DIR = STORAGE_ROOT / "driver_docs"
DEFAULT_PAY_DOCS_DIR = STORAGE_ROOT / "pay_documents"
DEFAULT_COMPANY_DOCS_DIR = STORAGE_ROOT / "company_docs"
DEFAULT_APPLICANT_DL_DIR = DEFAULT_LOCAL_DIR / "applicant_dl"

APPLICANT_INTAKE_MODULES: frozenset[str] = frozenset({"applicant_dl", "applicant_docs"})


def staging_storage_root() -> Path:
    raw = (settings.staging_local_storage_dir or "").strip()
    if raw:
        return Path(raw).resolve()
    base = Path(settings.local_storage_dir or str(STORAGE_ROOT)).resolve()
    return base / "_staging"


@dataclass(frozen=True)
class StoredFile:
    storage_key: str
    original_filename: str | None
    content_type: str | None
    file_size_bytes: int
    sha256: str


class StorageKeyError(ValueError):
    """Storage key is absolute, traverses, or otherwise escapes its allowed root."""


def _assert_safe_storage_key(storage_key: str) -> None:
    """Reject absolute paths, null bytes, and parent-directory segments.

    Legitimate keys are a legacy flat filename or a relative tenant path. ``..``
    as a path segment is never a storage key.
    """
    if not isinstance(storage_key, str) or storage_key == "" or "\x00" in storage_key or "\\" in storage_key:
        raise StorageKeyError("invalid storage key")
    if storage_key.startswith("/"):
        raise StorageKeyError("invalid storage key")
    if len(storage_key) >= 2 and storage_key[1] == ":":
        raise StorageKeyError("invalid storage key")
    parts = storage_key.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise StorageKeyError("invalid storage key")


def _path_inside(root: Path, candidate: Path) -> Path:
    """Resolve ``candidate`` and require it to stay inside ``root`` (symlink-safe)."""
    root_resolved = root.resolve()
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root_resolved):
        raise StorageKeyError("invalid storage key")
    return resolved


def _safe_filename(name: str | None) -> str:
    if not name:
        return "upload"
    base = os.path.basename(name).replace("\x00", "")
    base = re.sub(r"[^\w.\-]", "_", base)[:200]
    return base or "upload"


def build_storage_key(
    tenant_slug: str,
    module: str,
    entity_type: str,
    entity_id: str | int,
    filename: str,
) -> str:
    """Build stable storage key. First segment is tenant slug."""
    safe_mod = re.sub(r"[^\w\-]", "_", module)
    safe_entity = re.sub(r"[^\w\-]", "_", str(entity_type))
    safe_id = str(entity_id)
    safe_name = _safe_filename(filename)
    return f"{tenant_slug}/{safe_mod}/{safe_entity}/{safe_id}/{safe_name}"


def _resolve_legacy_key(storage_key: str, module: str, tenant_slug: str | None) -> str:
    """For legacy keys (no path), build full key for S3 or path for local."""
    if "/" in storage_key:
        return storage_key
    if tenant_slug:
        return f"{tenant_slug}/{module}/legacy/0/{storage_key}"
    return storage_key


class StorageBackend(ABC):
    @abstractmethod
    async def save_upload(
        self,
        tenant_slug: str,
        module: str,
        entity_type: str,
        entity_id: str | int,
        file: UploadFile,
    ) -> StoredFile:
        ...

    @abstractmethod
    async def save_bytes(
        self,
        tenant_slug: str,
        module: str,
        entity_type: str,
        entity_id: str | int,
        body: bytes,
        *,
        filename_hint: str,
        content_type: str | None = None,
    ) -> StoredFile:
        ...

    @abstractmethod
    def read_bytes(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> bytes:
        ...

    @abstractmethod
    def exists(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> bool:
        ...

    @abstractmethod
    def delete(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> None:
        ...

    def list_keys(self, prefix: str) -> list[str]:
        """Storage keys under a key prefix that contains '/' (used for controlled staging cleanup)."""
        raise NotImplementedError

    def resolve_path(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> Path | None:
        """Local only: return filesystem path for FileResponse. S3 returns None."""
        return None


class LocalStorageBackend(StorageBackend):
    def __init__(self, storage_root: Path | None = None) -> None:
        self._root_override = Path(storage_root).resolve() if storage_root else None

    def _storage_root(self) -> Path:
        if self._root_override is not None:
            return self._root_override
        return Path(settings.local_storage_dir or str(STORAGE_ROOT)).resolve()

    def _module_dir(self, module: str) -> Path:
        roots = {
            "driver_docs": DEFAULT_LOCAL_DIR,
            "applicant_dl": DEFAULT_APPLICANT_DL_DIR,
            "applicant_docs": DEFAULT_LOCAL_DIR / "applicant_docs",
            "company_docs": DEFAULT_COMPANY_DOCS_DIR,
            "pay_documents": DEFAULT_PAY_DOCS_DIR,
        }
        base = roots.get(module, DEFAULT_LOCAL_DIR)
        if settings.company_docs_dir and module == "company_docs":
            base = Path(settings.company_docs_dir)
        elif settings.local_storage_dir:
            try:
                rel = base.relative_to(STORAGE_ROOT)
                base = Path(settings.local_storage_dir) / rel
            except ValueError:
                base = Path(settings.local_storage_dir)
        return Path(base).resolve()

    def _key_to_path(self, storage_key: str, module: str | None, tenant_slug: str | None) -> Path:
        """Map a storage key to a path inside the storage root, or a legacy module dir.

        Keys that contain ``/`` stay under the storage root (tenant/module/... layout),
        including company documents saved with that layout. A flat key (no ``/``) is a
        legacy filename and stays inside the module directory. ``company_docs`` may use
        an external directory from settings; that directory is the root for flat keys only.
        """
        _assert_safe_storage_key(storage_key)
        if "/" in storage_key:
            root = self._storage_root()
            return _path_inside(root, root / storage_key)
        mod = module or "driver_docs"
        base = self._module_dir(mod)
        return _path_inside(base, base / storage_key)

    async def save_upload(
        self,
        tenant_slug: str,
        module: str,
        entity_type: str,
        entity_id: str | int,
        file: UploadFile,
    ) -> StoredFile:
        original = _safe_filename(file.filename)
        ext = Path(original).suffix.lower()[:10] or ".bin"
        key = build_storage_key(tenant_slug, module, entity_type, entity_id, f"{uuid.uuid4().hex}{ext}")
        dest = self._storage_root() / key
        dest.parent.mkdir(parents=True, exist_ok=True)

        h = hashlib.sha256()
        size = 0
        with open(dest, "wb") as f:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                size += len(chunk)

        return StoredFile(
            storage_key=key,
            original_filename=original,
            content_type=file.content_type,
            file_size_bytes=size,
            sha256=h.hexdigest(),
        )

    async def save_bytes(
        self,
        tenant_slug: str,
        module: str,
        entity_type: str,
        entity_id: str | int,
        body: bytes,
        *,
        filename_hint: str,
        content_type: str | None = None,
    ) -> StoredFile:
        original = _safe_filename(filename_hint)
        ext = Path(original).suffix.lower()[:10] or ".bin"
        key = build_storage_key(tenant_slug, module, entity_type, entity_id, f"{uuid.uuid4().hex}{ext}")
        dest = self._storage_root() / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        return StoredFile(
            storage_key=key,
            original_filename=original,
            content_type=content_type,
            file_size_bytes=len(body),
            sha256=hashlib.sha256(body).hexdigest(),
        )

    def read_bytes(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> bytes:
        path = self._key_to_path(storage_key, module, tenant_slug)
        return path.read_bytes()

    def stream_chunks(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
        chunk_size: int = 1024 * 256,
    ) -> Iterator[bytes]:
        """Stream file in chunks. Avoids loading entire file into memory."""
        path = self._key_to_path(storage_key, module, tenant_slug)
        with open(path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk

    def exists(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> bool:
        try:
            path = self._key_to_path(storage_key, module, tenant_slug)
        except StorageKeyError:
            return False
        return path.is_file()

    def list_keys(self, prefix: str) -> list[str]:
        _assert_safe_storage_key(prefix)
        root = self._storage_root()
        base = _path_inside(root, root / prefix.rstrip("/"))
        if not base.is_dir():
            return []
        return sorted(str(p.relative_to(root)) for p in base.rglob("*") if p.is_file())

    def delete(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> None:
        try:
            path = self._key_to_path(storage_key, module, tenant_slug)
        except StorageKeyError:
            return
        if path.is_file():
            path.unlink()

    def resolve_path(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> Path | None:
        return self._key_to_path(storage_key, module, tenant_slug)


class S3StorageBackend(StorageBackend):
    def __init__(self) -> None:
        import boto3
        self._client = boto3.client("s3", region_name=settings.aws_region)
        self._bucket = settings.s3_bucket
        self._prefix = (settings.s3_prefix or "").rstrip("/")

    def _full_key(self, storage_key: str, module: str | None, tenant_slug: str | None) -> str:
        _assert_safe_storage_key(storage_key)
        if "/" in storage_key:
            k = storage_key
        else:
            k = _resolve_legacy_key(storage_key, module or "driver_docs", tenant_slug)
        if self._prefix:
            return f"{self._prefix}/{k}".lstrip("/")
        return k

    async def save_upload(
        self,
        tenant_slug: str,
        module: str,
        entity_type: str,
        entity_id: str | int,
        file: UploadFile,
    ) -> StoredFile:
        original = _safe_filename(file.filename)
        ext = Path(original).suffix.lower()[:10] or ".bin"
        key = build_storage_key(tenant_slug, module, entity_type, entity_id, f"{uuid.uuid4().hex}{ext}")
        full_key = self._full_key(key, module, tenant_slug)

        h = hashlib.sha256()
        body = b""
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            body += chunk
            h.update(chunk)

        extra = {}
        if file.content_type:
            extra["ContentType"] = file.content_type

        self._client.put_object(
            Bucket=self._bucket,
            Key=full_key,
            Body=body,
            **extra,
        )

        return StoredFile(
            storage_key=key,
            original_filename=original,
            content_type=file.content_type,
            file_size_bytes=len(body),
            sha256=h.hexdigest(),
        )

    async def save_bytes(
        self,
        tenant_slug: str,
        module: str,
        entity_type: str,
        entity_id: str | int,
        body: bytes,
        *,
        filename_hint: str,
        content_type: str | None = None,
    ) -> StoredFile:
        original = _safe_filename(filename_hint)
        ext = Path(original).suffix.lower()[:10] or ".bin"
        key = build_storage_key(tenant_slug, module, entity_type, entity_id, f"{uuid.uuid4().hex}{ext}")
        full_key = self._full_key(key, module, tenant_slug)
        extra = {}
        if content_type:
            extra["ContentType"] = content_type
        self._client.put_object(Bucket=self._bucket, Key=full_key, Body=body, **extra)
        return StoredFile(
            storage_key=key,
            original_filename=original,
            content_type=content_type,
            file_size_bytes=len(body),
            sha256=hashlib.sha256(body).hexdigest(),
        )

    def read_bytes(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> bytes:
        full_key = self._full_key(storage_key, module, tenant_slug)
        resp = self._client.get_object(Bucket=self._bucket, Key=full_key)
        return resp["Body"].read()

    def stream_chunks(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
        chunk_size: int = 1024 * 256,
    ) -> Iterator[bytes]:
        """Stream file in chunks. Avoids loading entire file into memory."""
        full_key = self._full_key(storage_key, module, tenant_slug)
        resp = self._client.get_object(Bucket=self._bucket, Key=full_key)
        body = resp["Body"]
        while True:
            chunk = body.read(chunk_size)
            if not chunk:
                break
            yield chunk

    def exists(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> bool:
        try:
            full_key = self._full_key(storage_key, module, tenant_slug)
        except StorageKeyError:
            return False
        try:
            self._client.head_object(Bucket=self._bucket, Key=full_key)
            return True
        except Exception:
            return False

    def list_keys(self, prefix: str) -> list[str]:
        _assert_safe_storage_key(prefix)
        full = self._full_key(prefix.rstrip("/") + "/", None, None)
        strip = f"{self._prefix}/" if self._prefix else ""
        keys: list[str] = []
        token = None
        while True:
            kw = {"Bucket": self._bucket, "Prefix": full}
            if token:
                kw["ContinuationToken"] = token
            resp = self._client.list_objects_v2(**kw)
            for o in resp.get("Contents", []):
                k = o["Key"]
                keys.append(k[len(strip):] if strip and k.startswith(strip) else k)
            if not resp.get("IsTruncated"):
                return sorted(keys)
            token = resp.get("NextContinuationToken")

    def delete(
        self,
        storage_key: str,
        module: str | None = None,
        tenant_slug: str | None = None,
    ) -> None:
        try:
            full_key = self._full_key(storage_key, module, tenant_slug)
        except StorageKeyError:
            return
        try:
            self._client.delete_object(Bucket=self._bucket, Key=full_key)
        except Exception:
            pass


_durable_engine: StorageBackend | None = None
_staging_engine: LocalStorageBackend | None = None


def reset_storage_backends_for_tests() -> None:
    global _durable_engine, _staging_engine
    _durable_engine = None
    _staging_engine = None


def get_staging_storage() -> LocalStorageBackend:
    global _staging_engine
    if _staging_engine is None:
        root = staging_storage_root()
        root.mkdir(parents=True, exist_ok=True)
        _staging_engine = LocalStorageBackend(storage_root=root)
    return _staging_engine


def get_durable_storage() -> StorageBackend:
    global _durable_engine
    if _durable_engine is None:
        from app.core.config import durable_storage_allows_local, enforce_storage_provider_policy

        enforce_storage_provider_policy()
        provider = (settings.storage_provider or "s3").lower()
        if provider == "s3":
            _durable_engine = S3StorageBackend()
        elif provider == "local" and durable_storage_allows_local():
            _durable_engine = LocalStorageBackend()
        else:
            raise RuntimeError(
                f"Durable storage provider {provider!r} is not permitted in this environment."
            )
    return _durable_engine


def get_storage() -> StorageBackend:
    """Durable tenant documents on S3 (local durable allowed in test/ci only)."""
    return get_durable_storage()


def applicant_blob_exists(
    storage_key: str,
    module: str,
    tenant_slug: str | None,
) -> bool:
    """Staging first, then durable — in-progress or legacy keys keep working."""
    staging = get_staging_storage()
    try:
        if staging.exists(storage_key, module, tenant_slug):
            return True
    except StorageKeyError:
        pass
    durable = get_durable_storage()
    try:
        return durable.exists(storage_key, module, tenant_slug)
    except StorageKeyError:
        return False


def read_applicant_bytes(
    storage_key: str,
    module: str,
    tenant_slug: str | None,
) -> bytes:
    staging = get_staging_storage()
    try:
        if staging.exists(storage_key, module, tenant_slug):
            return staging.read_bytes(storage_key, module, tenant_slug)
    except StorageKeyError:
        pass
    durable = get_durable_storage()
    return durable.read_bytes(storage_key, module, tenant_slug)


async def promote_applicant_blob_to_durable(
    *,
    storage_key: str,
    module: str,
    tenant_slug: str,
    filename_hint: str,
    content_type: str | None = None,
    delete_staging_after: bool = False,
) -> StoredFile:
    """Move in-progress applicant bytes to durable storage (S3 when configured), keeping the same key.

    Staging objects are removed only when ``delete_staging_after=True``. Callers should delete after
    the database transaction commits (see ``delete_applicant_staging_blobs``).
    """
    if module not in APPLICANT_INTAKE_MODULES:
        raise ValueError("invalid applicant module")
    body = read_applicant_bytes(storage_key, module, tenant_slug)
    stored = await put_bytes_at_storage_key(
        storage_key,
        body,
        filename_hint=filename_hint,
        content_type=content_type,
        module=module,
        tenant_slug=tenant_slug,
        allow_overwrite=True,
        backend=get_durable_storage(),
    )
    if delete_staging_after:
        delete_applicant_staging_blob(storage_key, module, tenant_slug)
    return stored


def delete_applicant_staging_blob(
    storage_key: str,
    module: str,
    tenant_slug: str | None,
) -> None:
    staging = get_staging_storage()
    try:
        if staging.exists(storage_key, module, tenant_slug):
            staging.delete(storage_key, module, tenant_slug)
    except StorageKeyError:
        pass


def delete_applicant_staging_blobs(
    blobs: list[tuple[str, str, str | None]],
) -> None:
    for storage_key, module, tenant_slug in blobs:
        delete_applicant_staging_blob(storage_key, module, tenant_slug)


def resolve_storage_path(storage_key: str, default_dir: Path | None = None) -> Path:
    """Resolve storage key to local path. Local backend only; use stream_for_download for S3."""
    backend = get_storage()
    if isinstance(backend, LocalStorageBackend):
        mod = "pay_documents" if (default_dir and DEFAULT_PAY_DOCS_DIR == default_dir) else "driver_docs"
        return backend._key_to_path(storage_key, mod, None)
    raise RuntimeError("resolve_storage_path only supported for local storage")


def resolve_applicant_dl_path(storage_key: str) -> Path:
    backend = get_storage()
    if isinstance(backend, LocalStorageBackend):
        return backend._key_to_path(storage_key, "applicant_dl", None)
    raise RuntimeError("resolve_applicant_dl_path only supported for local storage (PDF417)")


def resolve_applicant_doc_path(storage_key: str) -> Path:
    backend = get_storage()
    if isinstance(backend, LocalStorageBackend):
        return backend._key_to_path(storage_key, "applicant_docs", None)
    raise RuntimeError("resolve_applicant_doc_path only supported for local storage")


@contextmanager
def readable_path(storage_key: str, module: str, tenant_slug: str | None = None):
    """Yield a Path for reading. For S3, uses temp file (auto-cleaned)."""
    if module in APPLICANT_INTAKE_MODULES:
        staging = get_staging_storage()
        try:
            if staging.exists(storage_key, module, tenant_slug):
                yield staging._key_to_path(storage_key, module, tenant_slug)
                return
        except StorageKeyError:
            pass
    backend = get_durable_storage()
    if isinstance(backend, LocalStorageBackend):
        yield backend._key_to_path(storage_key, module, tenant_slug)
        return
    if module in APPLICANT_INTAKE_MODULES:
        data = read_applicant_bytes(storage_key, module, tenant_slug)
    else:
        data = backend.read_bytes(storage_key, module, tenant_slug)
    suffix = Path(storage_key).suffix or ".bin"
    fd, path_str = tempfile.mkstemp(suffix=suffix)
    try:
        os.write(fd, data)
        os.close(fd)
        yield Path(path_str)
    finally:
        Path(path_str).unlink(missing_ok=True)


async def _save_checked_upload(
    backend: StorageBackend, tenant_slug: str, module: str, entity_type: str, entity_id: str | int,
    file: UploadFile, *, allow_pdf: bool = True,
) -> StoredFile:
    """Every person, applicant and company upload passes the upload gate before anything is written."""
    try:
        body, name, content_type = check_upload(
            await file.read(MAX_BYTES + 1), file.filename, allow_pdf=allow_pdf
        )
    except UploadRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await backend.save_bytes(
        tenant_slug, module, entity_type, entity_id, body, filename_hint=name, content_type=content_type
    )


async def save_driver_doc_upload(tenant_slug: str, document_id: int, file: UploadFile) -> StoredFile:
    """Legacy name; stores under ``people_docs``."""
    return await _save_checked_upload(
        get_storage(), tenant_slug, "people_docs", "document", document_id, file
    )


async def save_person_doc_upload(
    tenant_slug: str, person_id: int, document_id: int, file: UploadFile
) -> StoredFile:
    return await _save_checked_upload(
        get_storage(), tenant_slug, "people_docs", "person", f"{person_id}/doc/{document_id}", file
    )


async def copy_storage_blob_to_person_document(
    *,
    tenant_slug: str,
    person_id: int,
    document_id: int,
    source_storage_key: str,
    source_module: str,
    filename_hint: str,
    content_type: str | None,
) -> StoredFile:
    """Copy bytes from applicant (or legacy) storage into a person document slot."""
    if source_module in APPLICANT_INTAKE_MODULES:
        body = read_applicant_bytes(source_storage_key, source_module, tenant_slug)
    else:
        body = get_durable_storage().read_bytes(source_storage_key, source_module, tenant_slug)
    durable = get_durable_storage()
    return await durable.save_bytes(
        tenant_slug,
        "people_docs",
        "person",
        f"{person_id}/doc/{document_id}",
        body,
        filename_hint=filename_hint,
        content_type=content_type,
    )


async def save_applicant_dl_upload(
    tenant_slug: str, application_id: int, file: UploadFile
) -> StoredFile:
    return await _save_checked_upload(
        get_staging_storage(), tenant_slug, "applicant_dl", "application", application_id, file, allow_pdf=False
    )


async def save_applicant_dl_processed_bytes(
    tenant_slug: str,
    application_id: int,
    body: bytes,
    *,
    original_storage_key: str,
) -> StoredFile:
    stem = Path(original_storage_key).name.rsplit(".", 1)[0]
    return await get_staging_storage().save_bytes(
        tenant_slug,
        "applicant_dl",
        "application",
        application_id,
        body,
        filename_hint=f"{stem}_processed.jpg",
        content_type="image/jpeg",
    )


def _s3_directory_prefix(
    backend: S3StorageBackend,
    directory_prefix: str,
    module: str,
    tenant_slug: str,
) -> str:
    """Return a list_objects prefix that still ends with ``/``.

    Object-key validation rejects a trailing slash. Validate the ``__purge__``
    marker key, then strip that marker so the listed prefix is unchanged.
    """
    if not directory_prefix.endswith("/"):
        raise StorageKeyError("invalid storage key")
    full_marker = backend._full_key(f"{directory_prefix}__purge__", module, tenant_slug)
    marker = "__purge__"
    if not full_marker.endswith(marker):
        raise StorageKeyError("invalid storage key")
    return full_marker[: -len(marker)]


_APPLICANT_PURGE_MODULES = frozenset({"applicant_dl", "applicant_docs"})


def purge_applicant_dl_application(
    tenant_slug: str, application_id: int, module: str = "applicant_dl"
) -> int:
    """Delete all stored applicant files of ``module`` for one application (local or S3).

    Only the applicant-owned prefixes ``{tenant}/applicant_dl|applicant_docs/application/{id}/``
    can be purged.
    """
    import shutil

    if module not in _APPLICANT_PURGE_MODULES:
        raise StorageKeyError("invalid storage key")
    if int(application_id) <= 0:
        raise StorageKeyError("invalid storage key")
    prefix = f"{tenant_slug}/{module}/application/{int(application_id)}/"
    deleted = 0
    staging = get_staging_storage()
    try:
        staging_dir = staging._key_to_path(f"{prefix}__purge__", module, tenant_slug).parent
        if staging_dir.is_dir():
            deleted += sum(1 for p in staging_dir.iterdir() if p.is_file())
            shutil.rmtree(staging_dir)
    except (StorageKeyError, OSError):
        pass
    backend = get_durable_storage()
    if isinstance(backend, LocalStorageBackend):
        dir_path = backend._key_to_path(f"{prefix}__purge__", module, tenant_slug).parent
        if not dir_path.is_dir():
            return deleted
        count = sum(1 for p in dir_path.iterdir() if p.is_file())
        shutil.rmtree(dir_path)
        return deleted + count
    if isinstance(backend, S3StorageBackend):
        full_prefix = _s3_directory_prefix(backend, prefix, module, tenant_slug)
        s3_deleted = 0
        token: str | None = None
        while True:
            kwargs: dict = {"Bucket": backend._bucket, "Prefix": full_prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = backend._client.list_objects_v2(**kwargs)
            contents = resp.get("Contents") or []
            if not contents:
                break
            keys = [{"Key": item["Key"]} for item in contents]
            backend._client.delete_objects(Bucket=backend._bucket, Delete={"Objects": keys})
            s3_deleted += len(keys)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return deleted + s3_deleted
    return deleted


async def save_applicant_doc_upload(
    tenant_slug: str, application_id: int, file: UploadFile
) -> StoredFile:
    return await _save_checked_upload(
        get_staging_storage(), tenant_slug, "applicant_docs", "application", application_id, file
    )


async def save_company_doc_upload(tenant_slug: str, company_id: int, file: UploadFile) -> StoredFile:
    return await _save_checked_upload(
        get_storage(), tenant_slug, "company_docs", "company", company_id, file
    )


async def save_fuel_bvd_import_bytes(
    tenant_slug: str,
    import_id: str,
    body: bytes,
    *,
    filename_hint: str,
) -> StoredFile:
    """Store original BVD PDF for Implementation 1 extraction review."""
    return await get_storage().save_bytes(
        tenant_slug,
        "fuel_bvd",
        "import",
        import_id,
        body,
        filename_hint=filename_hint,
        content_type="application/pdf",
    )


async def save_fuel_nationwide_import_bytes(
    tenant_slug: str,
    import_id: str,
    body: bytes,
    *,
    filename_hint: str,
) -> StoredFile:
    return await get_storage().save_bytes(
        tenant_slug,
        "fuel_nationwide",
        "import",
        import_id,
        body,
        filename_hint=filename_hint,
        content_type="application/pdf",
    )


async def save_fuel_nationwide_stage_bytes(
    tenant_slug: str,
    stage_id: str,
    body: bytes,
    *,
    filename_hint: str,
    content_type: str = "application/pdf",
) -> StoredFile:
    return await get_storage().save_bytes(
        tenant_slug,
        "fuel_nationwide_stage",
        "stage",
        stage_id,
        body,
        filename_hint=filename_hint,
        content_type=content_type,
    )


def purge_fuel_nationwide_stage_files(tenant_slug: str, stage_id: str) -> int:
    import shutil

    backend = get_storage()
    prefix = f"{tenant_slug}/fuel_nationwide_stage/stage/{stage_id}/"
    if isinstance(backend, LocalStorageBackend):
        dir_path = backend._key_to_path(f"{prefix}__purge__", "fuel_nationwide_stage", tenant_slug).parent
        if not dir_path.is_dir():
            return 0
        count = sum(1 for p in dir_path.iterdir() if p.is_file())
        shutil.rmtree(dir_path, ignore_errors=True)
        return count
    if isinstance(backend, S3StorageBackend):
        full_prefix = _s3_directory_prefix(backend, prefix, "fuel_nationwide_stage", tenant_slug)
        deleted = 0
        token: str | None = None
        while True:
            kwargs: dict = {"Bucket": backend._bucket, "Prefix": full_prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = backend._client.list_objects_v2(**kwargs)
            contents = resp.get("Contents") or []
            if not contents:
                break
            keys = [{"Key": item["Key"]} for item in contents]
            backend._client.delete_objects(Bucket=backend._bucket, Delete={"Objects": keys})
            deleted += len(keys)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return deleted
    return 0


def purge_fuel_nationwide_import_files(tenant_slug: str, import_id: str) -> int:
    import shutil

    backend = get_storage()
    prefix = f"{tenant_slug}/fuel_nationwide/import/{import_id}/"
    if isinstance(backend, LocalStorageBackend):
        dir_path = backend._key_to_path(f"{prefix}__purge__", "fuel_nationwide", tenant_slug).parent
        if not dir_path.is_dir():
            return 0
        count = sum(1 for p in dir_path.iterdir() if p.is_file())
        shutil.rmtree(dir_path, ignore_errors=True)
        return count
    if isinstance(backend, S3StorageBackend):
        full_prefix = _s3_directory_prefix(backend, prefix, "fuel_nationwide", tenant_slug)
        deleted = 0
        token: str | None = None
        while True:
            kwargs: dict = {"Bucket": backend._bucket, "Prefix": full_prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = backend._client.list_objects_v2(**kwargs)
            contents = resp.get("Contents") or []
            if not contents:
                break
            keys = [{"Key": item["Key"]} for item in contents]
            backend._client.delete_objects(Bucket=backend._bucket, Delete={"Objects": keys})
            deleted += len(keys)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return deleted
    return 0


async def save_fuel_bvd_stage_bytes(
    tenant_slug: str,
    stage_id: str,
    body: bytes,
    *,
    filename_hint: str,
    content_type: str = "application/pdf",
) -> StoredFile:
    """Temporary BVD source file before Process commits permanent evidence."""
    return await get_storage().save_bytes(
        tenant_slug,
        "fuel_bvd_stage",
        "stage",
        stage_id,
        body,
        filename_hint=filename_hint,
        content_type=content_type,
    )


def purge_fuel_bvd_stage_files(tenant_slug: str, stage_id: str) -> int:
    """Delete all objects under fuel_bvd_stage/stage/{stage_id}/ (idempotent)."""
    import shutil

    backend = get_storage()
    prefix = f"{tenant_slug}/fuel_bvd_stage/stage/{stage_id}/"
    if isinstance(backend, LocalStorageBackend):
        dir_path = backend._key_to_path(f"{prefix}__purge__", "fuel_bvd_stage", tenant_slug).parent
        if not dir_path.is_dir():
            return 0
        count = sum(1 for p in dir_path.iterdir() if p.is_file())
        shutil.rmtree(dir_path, ignore_errors=True)
        return count
    if isinstance(backend, S3StorageBackend):
        full_prefix = _s3_directory_prefix(backend, prefix, "fuel_bvd_stage", tenant_slug)
        deleted = 0
        token: str | None = None
        while True:
            kwargs: dict = {"Bucket": backend._bucket, "Prefix": full_prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = backend._client.list_objects_v2(**kwargs)
            contents = resp.get("Contents") or []
            if not contents:
                break
            keys = [{"Key": item["Key"]} for item in contents]
            backend._client.delete_objects(Bucket=backend._bucket, Delete={"Objects": keys})
            deleted += len(keys)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return deleted
    return 0


def purge_fuel_bvd_import_files(tenant_slug: str, import_id: str) -> int:
    """Best-effort delete permanent import objects (orphan cleanup on failed commit)."""
    import shutil

    backend = get_storage()
    prefix = f"{tenant_slug}/fuel_bvd/import/{import_id}/"
    if isinstance(backend, LocalStorageBackend):
        dir_path = backend._key_to_path(f"{prefix}__purge__", "fuel_bvd", tenant_slug).parent
        if not dir_path.is_dir():
            return 0
        count = sum(1 for p in dir_path.iterdir() if p.is_file())
        shutil.rmtree(dir_path, ignore_errors=True)
        return count
    if isinstance(backend, S3StorageBackend):
        full_prefix = _s3_directory_prefix(backend, prefix, "fuel_bvd", tenant_slug)
        deleted = 0
        token: str | None = None
        while True:
            kwargs: dict = {"Bucket": backend._bucket, "Prefix": full_prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = backend._client.list_objects_v2(**kwargs)
            contents = resp.get("Contents") or []
            if not contents:
                break
            keys = [{"Key": item["Key"]} for item in contents]
            backend._client.delete_objects(Bucket=backend._bucket, Delete={"Objects": keys})
            deleted += len(keys)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return deleted
    return 0



def _content_type_from_suffix(storage_key: str, default: str = "application/octet-stream") -> str:
    suf = Path(storage_key).suffix.lower()
    if suf in (".jpg", ".jpeg"):
        return "image/jpeg"
    if suf == ".png":
        return "image/png"
    if suf == ".pdf":
        return "application/pdf"
    return default


def _applicant_file_response_backend(
    storage_key: str,
    module: str,
    tenant_slug: str | None,
) -> tuple[StorageBackend, bool]:
    """Return backend and whether the blob lives on staging (applicant modules only)."""
    if module not in APPLICANT_INTAKE_MODULES:
        return get_durable_storage(), False
    staging = get_staging_storage()
    try:
        if staging.exists(storage_key, module, tenant_slug):
            return staging, True
    except StorageKeyError:
        pass
    return get_durable_storage(), False


def serve_file(
    storage_key: str,
    module: str,
    tenant_slug: str | None = None,
    filename: str | None = None,
    content_type: str | None = None,
) -> Response:
    """Serve a file (inline display). Works for local and S3. Streams for large files."""
    from fastapi import HTTPException
    backend, _ = _applicant_file_response_backend(storage_key, module, tenant_slug)
    ct = content_type or _content_type_from_suffix(storage_key)
    fname = filename or Path(storage_key).name or "file"
    try:
        _assert_safe_storage_key(storage_key)
    except StorageKeyError:
        raise HTTPException(status_code=404, detail="File not found")
    if isinstance(backend, LocalStorageBackend):
        try:
            path = backend._key_to_path(storage_key, module, tenant_slug)
        except StorageKeyError:
            raise HTTPException(status_code=404, detail="File not found")
        if not path.is_file():
            raise HTTPException(status_code=404, detail="File not found")
        return FileResponse(path, media_type=ct, filename=fname, content_disposition_type="inline")
    try:
        found = (
            applicant_blob_exists(storage_key, module, tenant_slug or "")
            if module in APPLICANT_INTAKE_MODULES
            else backend.exists(storage_key, module, tenant_slug)
        )
    except StorageKeyError:
        raise HTTPException(status_code=404, detail="File not found")
    if not found:
        raise HTTPException(status_code=404, detail="File not found")
    headers = {"Content-Disposition": f'inline; filename="{fname}"'}
    return StreamingResponse(
        backend.stream_chunks(storage_key, module, tenant_slug),
        media_type=ct,
        headers=headers,
    )


async def save_toll_csv_file_bytes(
    tenant_slug: str,
    intake_token: str,
    body: bytes,
    *,
    filename_hint: str,
) -> StoredFile:
    """Store original Toll CSV FILE bytes. Pointer goes on toll_source_batches.source_storage_ref."""
    return await get_storage().save_bytes(
        tenant_slug,
        "toll",
        "csv",
        intake_token,
        body,
        filename_hint=filename_hint,
        content_type="text/csv",
    )


def delete_toll_csv_file(
    storage_key: str,
    *,
    tenant_slug: str | None = None,
) -> None:
    """Remove one Toll CSV object previously saved by save_toll_csv_file_bytes."""
    get_storage().delete(storage_key, module="toll", tenant_slug=tenant_slug)


async def save_toll_pdf_file_bytes(
    tenant_slug: str,
    intake_token: str,
    body: bytes,
    *,
    filename_hint: str,
) -> StoredFile:
    """Store original Toll PDF FILE bytes. Pointer stays on toll_source_batches.source_storage_ref."""
    return await get_storage().save_bytes(
        tenant_slug,
        "toll",
        "pdf",
        intake_token,
        body,
        filename_hint=filename_hint,
        content_type="application/pdf",
    )


def delete_toll_pdf_file(
    storage_key: str,
    *,
    tenant_slug: str | None = None,
) -> None:
    """Remove one Toll PDF object previously saved by save_toll_pdf_file_bytes."""
    get_storage().delete(storage_key, module="toll", tenant_slug=tenant_slug)


async def put_bytes_at_storage_key(
    storage_key: str,
    body: bytes,
    *,
    filename_hint: str = "upload.pdf",
    content_type: str | None = "application/octet-stream",
    module: str | None = None,
    tenant_slug: str | None = None,
    allow_overwrite: bool = False,
    backend: StorageBackend | None = None,
) -> StoredFile:
    """Persist bytes at an exact storage key (callers that need replace-on-retry must opt in).

    Default ``allow_overwrite=False``: raises ``FileExistsError`` if the key already exists.
    Existing ``save_bytes`` / ``save_upload`` paths are unchanged and do not use this helper.
    """
    if not storage_key or ".." in storage_key or storage_key.startswith("/"):
        raise ValueError("invalid storage_key")
    backend = backend or get_storage()
    if not allow_overwrite and backend.exists(storage_key, module, tenant_slug):
        raise FileExistsError(f"storage key already exists: {storage_key}")
    original = _safe_filename(filename_hint)
    digest = hashlib.sha256(body).hexdigest()
    if isinstance(backend, LocalStorageBackend):
        dest = backend._key_to_path(storage_key, module, tenant_slug)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    elif isinstance(backend, S3StorageBackend):
        full_key = backend._full_key(storage_key, module, tenant_slug)
        extra: dict[str, str] = {}
        if content_type:
            extra["ContentType"] = content_type
        backend._client.put_object(Bucket=backend._bucket, Key=full_key, Body=body, **extra)
    else:
        raise RuntimeError("unsupported storage backend")
    return StoredFile(
        storage_key=storage_key,
        original_filename=original,
        content_type=content_type,
        file_size_bytes=len(body),
        sha256=digest,
    )


async def save_fuel_manual_entry_stage_bytes(
    tenant_slug: str,
    stage_id: str,
    body: bytes,
    *,
    filename_hint: str,
    content_type: str = "application/pdf",
) -> StoredFile:
    """Receipt attachment for manual fuel entry draft (pre-Process evidence)."""
    return await get_storage().save_bytes(
        tenant_slug,
        "fuel_manual_entry_stage",
        "stage",
        stage_id,
        body,
        filename_hint=filename_hint,
        content_type=content_type,
    )


def download_response(
    storage_key: str,
    module: str = "pay_documents",
    tenant_slug: str | None = None,
    content_type: str = "application/pdf",
    filename: str | None = None,
    disposition: Literal["attachment", "inline"] = "attachment",
) -> Response:
    """Return FileResponse (local) or StreamingResponse (S3) for document download. Streams for large files."""
    from fastapi import HTTPException
    backend = get_storage()
    fname = filename or Path(storage_key).name or "document.pdf"
    if disposition not in ("attachment", "inline"):
        disposition = "attachment"
    try:
        _assert_safe_storage_key(storage_key)
    except StorageKeyError:
        raise HTTPException(status_code=404, detail="Document file not found")
    if isinstance(backend, LocalStorageBackend):
        try:
            path = backend._key_to_path(storage_key, module, tenant_slug)
        except StorageKeyError:
            raise HTTPException(status_code=404, detail="Document file not found")
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Document file not found")
        return FileResponse(
            path,
            media_type=content_type,
            filename=fname,
            content_disposition_type=disposition,
        )
    try:
        found = backend.exists(storage_key, module, tenant_slug)
    except StorageKeyError:
        raise HTTPException(status_code=404, detail="Document file not found")
    if not found:
        raise HTTPException(status_code=404, detail="Document file not found")
    headers = {"Content-Disposition": f'{disposition}; filename="{fname}"'}
    return StreamingResponse(
        backend.stream_chunks(storage_key, module, tenant_slug),
        media_type=content_type,
        headers=headers,
    )
