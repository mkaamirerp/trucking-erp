"""Fernet encryption for applicant / people tax identifiers (SSN/SIN).

Uses PII_ENCRYPTION_KEY — separate from INTEGRATION_SECRET_ENCRYPTION_KEY.
Generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

_fernet: Fernet | None = None


def _get_pii_fernet() -> Fernet:
    global _fernet
    if _fernet is not None:
        return _fernet
    env_key = (getattr(settings, "pii_encryption_key", None) or "").strip()
    if not env_key or len(env_key) != 44:
        raise RuntimeError(
            "PII_ENCRYPTION_KEY must be set (44-char Fernet key). "
            'Generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    try:
        _fernet = Fernet(env_key.encode("utf-8"))
        return _fernet
    except Exception as e:
        raise RuntimeError(f"PII_ENCRYPTION_KEY invalid: {e}") from e


def encrypt_tax_identifier(plaintext: str) -> bytes:
    return _get_pii_fernet().encrypt(plaintext.encode("utf-8"))


def decrypt_tax_identifier(ciphertext: bytes) -> str:
    try:
        return _get_pii_fernet().decrypt(ciphertext).decode("utf-8")
    except InvalidToken:
        raise ValueError("pii_decrypt_failed") from None
