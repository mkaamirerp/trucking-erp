"""Fernet encryption for applicant / people tax identifiers (SSN/SIN).

Uses PII_ENCRYPTION_KEY — separate from INTEGRATION_SECRET_ENCRYPTION_KEY.
Generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

_fernet: Fernet | None = None


class PiiEncryptionKeyMissingError(RuntimeError):
    """Raised when tax id must be encrypted but PII_ENCRYPTION_KEY is unset or invalid."""


def pii_encryption_configured() -> bool:
    env_key = (getattr(settings, "pii_encryption_key", None) or "").strip()
    return bool(env_key) and len(env_key) == 44


def _get_pii_fernet() -> Fernet:
    global _fernet
    if _fernet is not None:
        return _fernet
    env_key = (getattr(settings, "pii_encryption_key", None) or "").strip()
    if not env_key or len(env_key) != 44:
        raise PiiEncryptionKeyMissingError(
            "Tax ID storage is not configured (PII_ENCRYPTION_KEY missing or invalid). "
            "Contact your administrator."
        )
    try:
        _fernet = Fernet(env_key.encode("utf-8"))
        return _fernet
    except Exception as e:
        raise PiiEncryptionKeyMissingError(f"PII_ENCRYPTION_KEY invalid: {e}") from e


def encrypt_tax_identifier(plaintext: str) -> bytes:
    return _get_pii_fernet().encrypt(plaintext.encode("utf-8"))


def decrypt_tax_identifier(ciphertext: bytes) -> str:
    try:
        return _get_pii_fernet().decrypt(ciphertext).decode("utf-8")
    except InvalidToken:
        raise ValueError("pii_decrypt_failed") from None
