"""Tenant-scoped AWS SSM Parameter Store (SecureString) credential store for company mailboxes.

One parameter per credential generation: ``/truckerp/<env>/tenants/<tenant_id>/mail/<mailbox_id>/<generation-uuid>``. A store instance
is bound to ONE tenant and refuses every name outside that tenant's prefix, so a bug can never read or write another company's secret.
The platform secrets (``/truckerp/<env>/platform/...``, SES) live under a different prefix and are never reachable from here.
Parameters are never overwritten: a new password is a new generation (new parameter, version 1); ``put`` returns the SSM version number
that the database records next to the name. The database keeps only name + version.

IAM needed (proposal, not applied): ssm:PutParameter, ssm:GetParameter, ssm:DeleteParameter on
``arn:aws:ssm:<region>:<account>:parameter/truckerp/<env>/tenants/*/mail/*`` and kms:Encrypt/Decrypt on the key used for SecureString.
"""
from __future__ import annotations

import json
import uuid


class CredentialStoreError(Exception):
    """Short class code only; never the secret, never the AWS response body."""


class SsmCredentialStore:
    def __init__(self, ssm_client, *, env: str, tenant_id: int, kms_key_id: str | None = None):
        if not env or "/" in env or not isinstance(tenant_id, int) or tenant_id <= 0:
            raise ValueError("env and a positive integer tenant_id are required")
        self._ssm, self._kms, self.tenant_id = ssm_client, kms_key_id, tenant_id
        self.prefix = f"/truckerp/{env}/tenants/{tenant_id}/mail/"

    @classmethod
    def from_settings(cls, tenant_id: int, *, env: str, region: str, kms_key_id: str | None = None) -> "SsmCredentialStore":
        import boto3
        return cls(boto3.client("ssm", region_name=region), env=env, tenant_id=tenant_id, kms_key_id=kms_key_id)

    def new_name(self, tenant_id: int, mailbox_id: int) -> str:
        if tenant_id != self.tenant_id:
            raise CredentialStoreError("wrong_tenant")
        return f"{self.prefix}{int(mailbox_id)}/{uuid.uuid4().hex}"

    def _check(self, name: str) -> None:
        rest = name[len(self.prefix):] if name.startswith(self.prefix) else ""
        parts = rest.split("/")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isalnum():
            raise CredentialStoreError("name_outside_tenant_prefix")

    def put(self, name: str, value: dict) -> int:
        self._check(name)
        args = dict(Name=name, Value=json.dumps(value), Type="SecureString", Overwrite=False, Tier="Standard",
                    Tags=[{"Key": "tenant_id", "Value": str(self.tenant_id)}, {"Key": "purpose", "Value": "company_mailbox"}])
        if self._kms:
            args["KeyId"] = self._kms
        try:
            return int(self._ssm.put_parameter(**args)["Version"])
        except Exception as e:
            raise CredentialStoreError(type(e).__name__) from None

    def put_new_version(self, name: str, value: dict) -> int:
        """Overwrite an existing parameter: SSM keeps the old version and returns the new one. Used only to store a rotated OAuth refresh token."""
        self._check(name)
        args = dict(Name=name, Value=json.dumps(value), Type="SecureString", Overwrite=True, Tier="Standard")
        if self._kms:
            args["KeyId"] = self._kms
        try:
            return int(self._ssm.put_parameter(**args)["Version"])
        except Exception as e:
            raise CredentialStoreError(type(e).__name__) from None

    def get(self, name: str, version: int) -> dict:
        self._check(name)
        try:
            r = self._ssm.get_parameter(Name=f"{name}:{int(version)}", WithDecryption=True)
            return json.loads(r["Parameter"]["Value"])
        except Exception as e:
            raise CredentialStoreError(type(e).__name__) from None

    def delete(self, name: str) -> None:
        self._check(name)
        try:
            self._ssm.delete_parameter(Name=name)
        except Exception as e:
            raise CredentialStoreError(type(e).__name__) from None
