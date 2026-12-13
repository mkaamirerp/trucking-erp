"""Temporary encrypted payload for EDITED emails (TR-01). AES-256-GCM; key derived (HKDF) from the existing integration secret
so no new secret is introduced. The request id is bound as associated data, so a payload copied onto another request fails to
decrypt. Rows live at most 24 hours (CHECK in the table) and are deleted in the outcome transaction and by ``sweep_payloads``."""
from __future__ import annotations

import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

KEY_ID = 1


def _key(key_id: int, master: bytes | None = None) -> bytes:
    if key_id != KEY_ID:
        raise ValueError(f"unknown payload key id {key_id}")
    secret = master or os.environ.get("INTEGRATION_SECRET_ENCRYPTION_KEY", "").encode()
    if not secret:
        raise RuntimeError("INTEGRATION_SECRET_ENCRYPTION_KEY is not set")
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"truckerp-email-payload-v1").derive(secret)


def _aad(tenant_id: int, request_id: int) -> bytes:
    return f"{int(tenant_id)}:{int(request_id)}".encode()


def encrypt_payload(tenant_id: int, request_id: int, content: dict, *, master: bytes | None = None) -> tuple[int, bytes, bytes]:
    nonce = os.urandom(12)
    ct = AESGCM(_key(KEY_ID, master)).encrypt(nonce, json.dumps(content, ensure_ascii=False).encode(), _aad(tenant_id, request_id))
    return KEY_ID, nonce, ct


def decrypt_payload(tenant_id: int, request_id: int, key_id: int, nonce: bytes, ciphertext: bytes, *, master: bytes | None = None) -> dict:
    return json.loads(AESGCM(_key(key_id, master)).decrypt(bytes(nonce), bytes(ciphertext), _aad(tenant_id, request_id)))
