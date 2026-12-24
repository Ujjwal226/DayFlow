import hashlib
import ipaddress
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Union

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

# Initialize Argon2id password hasher with pwdlib
_password_hash = PasswordHash((Argon2Hasher(),))

# Precomputed static Argon2id hash used to perform constant-work verification
# for nonexistent accounts without allocating a new hash on each request.
DUMMY_ARGON2_HASH: str = "$argon2id$v=19$m=65536,t=3,p=4$rHbj9qWVBp8nOYMO4ENa5Q$Fz5iQKcyWkKsOTmJdd/PpH8XFR+7XJW8xYP+vjhsvdQ"


def hash_password(password: str) -> str:
    """Hash password using Argon2id."""
    return _password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against Argon2id hash safely."""
    try:
        return _password_hash.verify(plain_password, hashed_password)
    except Exception:
        return False


def verify_dummy_password(plain_password: str) -> None:
    """
    Perform Argon2id verification against a precomputed static hash.

    Used when a requested account does not exist, ensuring execution time
    is equivalent to verifying an invalid password for an existing account,
    mitigating timing-based user enumeration.
    """
    try:
        _password_hash.verify(plain_password, DUMMY_ARGON2_HASH)
    except Exception:
        pass


def create_access_token(
    user_id: uuid.UUID,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate a signed JWT access token."""
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "iat": now.timestamp(),
        "exp": int(expire.timestamp()),
        "type": "access",
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
    }
    if extra_claims:
        payload.update(extra_claims)

    encoded_jwt = jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and strictly validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            options={"require": ["exp", "iat", "sub", "jti", "type", "iss", "aud"]},
        )
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError as exc:
        raise ValueError(f"Invalid token: {exc}")

    if payload.get("type") != "access":
        raise ValueError("Invalid token type")

    return payload


def generate_secure_token(nbytes: int = 48) -> str:
    """Generate a cryptographically secure random token string for refresh tokens."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Compute SHA-256 hash of a token string for safe storage in PostgreSQL."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def is_ip_in_trusted_proxies(client_ip_str: Optional[str]) -> bool:
    """
    Check if the direct peer IP belongs to configured trusted proxies.
    
    Safe against None, empty strings, invalid IP formats, and CIDR ranges.
    """
    if not client_ip_str or not settings.TRUSTED_PROXIES:
        return False

    client_ip_clean = client_ip_str.strip()
    if not client_ip_clean:
        return False

    trusted_list = settings.TRUSTED_PROXIES
    if isinstance(trusted_list, str):
        trusted_list = [trusted_list]

    for item in trusted_list:
        item = item.strip()
        if not item:
            continue
        if item.lower() == client_ip_clean.lower():
            return True
        try:
            ip = ipaddress.ip_address(client_ip_clean)
            if "/" in item:
                if ip in ipaddress.ip_network(item, strict=False):
                    return True
            else:
                if ip == ipaddress.ip_address(item):
                    return True
        except ValueError:
            continue

    return False


