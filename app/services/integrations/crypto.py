"""Shared Fernet encryption helpers for user-supplied integration API keys."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_config


class IntegrationCryptoError(Exception):
    """Raised when integration encryption key is missing or decryption fails."""


def _fernet() -> Fernet:
    key = (
        get_config("INTEGRATION_ENCRYPTION_KEY", "")
        or get_config("COPILOT_TOKEN_ENCRYPTION_KEY", "")
    )
    if not key:
        raise IntegrationCryptoError(
            "Integration encryption is not configured. Set INTEGRATION_ENCRYPTION_KEY or COPILOT_TOKEN_ENCRYPTION_KEY."
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise IntegrationCryptoError("Integration encryption key is invalid.") from None


def is_encryption_configured() -> bool:
    try:
        _fernet()
    except IntegrationCryptoError:
        return False
    return True


def encrypt_secret(secret: str | None) -> str | None:
    if not secret:
        return None
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError):
        raise IntegrationCryptoError("Stored integration credentials cannot be decrypted.") from None
