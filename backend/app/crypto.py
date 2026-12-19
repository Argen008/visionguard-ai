"""AES-GCM encryption at rest for camera credentials. Fernet keys are also accepted."""

from __future__ import annotations

import base64
import os

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from backend.app.config import get_settings

_NONCE_SIZE = 12


def _raw_key() -> bytes:
    settings = get_settings()
    raw = settings.camera_cred_key.strip()
    if not raw:
        # Deterministic development fallback derived from secret; production must set VG_CAMERA_CRED_KEY.
        raw = base64.urlsafe_b64encode(settings.secret_key.encode("utf-8").ljust(32, b"0")[:32]).decode()
    try:
        decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    encoded = raw.encode("utf-8")
    if len(encoded) == 32:
        return encoded
    return encoded.ljust(32, b"0")[:32]


def encrypt_secret(plaintext: str) -> bytes:
    key = _raw_key()
    nonce = os.urandom(_NONCE_SIZE)
    aes = AESGCM(key)
    ciphertext = aes.encrypt(nonce, plaintext.encode("utf-8"), None)
    return b"gcm:" + base64.urlsafe_b64encode(nonce + ciphertext)


def decrypt_secret(blob: bytes) -> str:
    if blob.startswith(b"gcm:"):
        payload = base64.urlsafe_b64decode(blob[4:])
        nonce, ciphertext = payload[:_NONCE_SIZE], payload[_NONCE_SIZE:]
        aes = AESGCM(_raw_key())
        return aes.decrypt(nonce, ciphertext, None).decode("utf-8")
    # Fernet fallback
    try:
        fernet_key = base64.urlsafe_b64encode(_raw_key())
        return Fernet(fernet_key).decrypt(blob).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise ValueError("Unable to decrypt camera credential") from exc
