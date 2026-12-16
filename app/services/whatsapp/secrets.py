"""WhatsApp credentials in AWS SSM (SecureString), one new parameter per save:
``/truckerp/<env>/tenants/<tenant_id>/whatsapp/<uuid>``. Separate from email; a store is bound to one company."""

from __future__ import annotations

import json
import os
import uuid


class SecretStoreError(Exception):
    """Short class name only; never a secret, never an AWS response body."""


class WhatsAppSecretStore:
    def __init__(self, ssm_client, *, env: str, tenant_id: int):
        if not env or "/" in env or tenant_id <= 0:
            raise ValueError("env and a positive tenant_id are required")
        self._ssm, self.tenant_id = ssm_client, tenant_id
        self.prefix = f"/truckerp/{env}/tenants/{tenant_id}/whatsapp/"

    def _check(self, name: str) -> None:
        if not (name.startswith(self.prefix) and name[len(self.prefix):].isalnum()):
            raise SecretStoreError("name_outside_tenant_prefix")

    def save(self, value: dict) -> tuple[str, int]:
        name = self.prefix + uuid.uuid4().hex
        try:
            r = self._ssm.put_parameter(Name=name, Value=json.dumps(value), Type="SecureString", Overwrite=False, Tier="Standard")
            return name, int(r["Version"])
        except Exception as e:
            raise SecretStoreError(type(e).__name__) from None

    def get(self, name: str, version: int) -> dict:
        self._check(name)
        try:
            r = self._ssm.get_parameter(Name=f"{name}:{int(version)}", WithDecryption=True)
            return json.loads(r["Parameter"]["Value"])
        except Exception as e:
            raise SecretStoreError(type(e).__name__) from None

    def delete(self, name: str) -> None:
        """Best effort: a replaced token should not stay behind."""
        self._check(name)
        try:
            self._ssm.delete_parameter(Name=name)
        except Exception:
            pass


def make_store(tenant_id: int) -> WhatsAppSecretStore:
    import boto3

    from app.core.config import settings

    env = (os.environ.get("WHATSAPP_SSM_ENV") or os.environ.get("EMAIL_SSM_ENV") or os.environ.get("SSM_ENV") or "").strip().lower()
    if not env:
        raise SecretStoreError("not_configured")
    return WhatsAppSecretStore(boto3.client("ssm", region_name=settings.aws_region), env=env, tenant_id=tenant_id)
