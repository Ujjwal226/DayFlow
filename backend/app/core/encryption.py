import base64
import hashlib
from typing import Optional
from cryptography.fernet import Fernet
from app.core.config import settings


def _get_fernet_key() -> bytes:
    """Derives or returns a valid 32-byte URL-safe base64-encoded Fernet key."""
    raw_key = settings.INTEGRATION_ENCRYPTION_KEY or settings.SECRET_KEY
    if not raw_key:
        raise ValueError("INTEGRATION_ENCRYPTION_KEY is required for token encryption")
    
    # If already a valid 32-byte base64 string, try decoding it
    try:
        decoded = base64.urlsafe_b64decode(raw_key.encode("utf-8"))
        if len(decoded) == 32:
            return raw_key.encode("utf-8")
    except Exception:
        pass

    # Deterministically derive 32 bytes using SHA-256 and base64-encode
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_secret(plaintext: Optional[str]) -> Optional[str]:
    """Encrypts plaintext string using Fernet (AES-128-CBC with HMAC-SHA256)."""
    if plaintext is None:
        return None
    key = _get_fernet_key()
    f = Fernet(key)
    encrypted_bytes = f.encrypt(plaintext.encode("utf-8"))
    return encrypted_bytes.decode("utf-8")


def decrypt_secret(ciphertext: Optional[str]) -> Optional[str]:
    """Decrypts ciphertext string using Fernet safely."""
    if ciphertext is None:
        return None
    key = _get_fernet_key()
    f = Fernet(key)
    decrypted_bytes = f.decrypt(ciphertext.encode("utf-8"))
    return decrypted_bytes.decode("utf-8")

