"""Symmetric encryption utilities for sensitive patient data.

Uses AES-128 via the Fernet symmetric encryption scheme from the
``cryptography`` library. All sensitive fields (patient name, email)
are encrypted before being persisted to the database and decrypted
on retrieval.

Key management:
  - Set ``ENCRYPTION_KEY`` env-var to a URL-safe base64-encoded 32-byte key.
  - Generate a new key with: ``from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())``
  - If the variable is not set, a stable *dev-only* key is auto-generated and
    emitted as a warning. Never use the auto-generated key in production.
"""

from __future__ import annotations

import base64
import os
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.logging import logger

_DEV_FALLBACK_KEY: bytes | None = None


@lru_cache(maxsize=1)
def _get_fernet() -> Fernet:
    """Returns a cached Fernet instance backed by the configured key.

    On first call the key is resolved from ``settings.ENCRYPTION_KEY``.
    If that setting is absent, a session-scoped dev key is generated.
    """
    global _DEV_FALLBACK_KEY

    raw_key = settings.ENCRYPTION_KEY
    if raw_key:
        key = raw_key.encode() if isinstance(raw_key, str) else raw_key
    else:
        # Dev-only: reuse a session-stable key to survive multiple calls
        if _DEV_FALLBACK_KEY is None:
            _DEV_FALLBACK_KEY = Fernet.generate_key()
            logger.warning(
                "ENCRYPTION_KEY is not set. Using a session-scoped dev key. "
                "Do NOT use this in production."
            )
        key = _DEV_FALLBACK_KEY

    return Fernet(key)


def encrypt_data(plain_text: str) -> str:
    """Encrypts a plaintext string and returns a URL-safe base64 token.

    Args:
        plain_text: The sensitive string to encrypt.

    Returns:
        A URL-safe base64 encoded ciphertext string suitable for DB storage.
    """
    fernet = _get_fernet()
    return fernet.encrypt(plain_text.encode()).decode()


def decrypt_data(cipher_text: str) -> str:
    """Decrypts a Fernet token back to the original plaintext.

    Args:
        cipher_text: The ciphertext string previously returned by ``encrypt_data``.

    Returns:
        The original plaintext string.

    Raises:
        ValueError: If the token is invalid or was encrypted with a different key.
    """
    fernet = _get_fernet()
    try:
        return fernet.decrypt(cipher_text.encode()).decode()
    except (InvalidToken, Exception) as exc:
        logger.error(f"Failed to decrypt data: {exc}")
        raise ValueError("Decryption failed: invalid token or mismatched key.") from exc
