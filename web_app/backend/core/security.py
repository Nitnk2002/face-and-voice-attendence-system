import hashlib
import secrets
import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional, Any, Dict
from jose import jwt, JWTError
from core.config import settings

LOCKED_PASSWORD_SENTINEL = "!LOCKED_NO_PASSWORD"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plaintext password against a bcrypt hash.
    Directly uses bcrypt to avoid passlib compatibility issues with bcrypt 4.0+.
    """
    if not plain_password or not hashed_password or hashed_password.startswith("!"):
        return False
    try:
        pw_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hash_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Hashes a plaintext password using native bcrypt."""
    pw_bytes = (password or "").encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def validate_password_strength(password: str) -> Optional[str]:
    """Returns an error message if password does not meet policy, else None."""
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if len(password.encode("utf-8")) > 72:
        return "Password must not exceed 72 bytes."
    return None


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generates a cryptographically secure URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    """Computes SHA-256 hex digest of an opaque token or IP address."""
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def create_access_token(
    subject: str | Any,
    role: str,
    session_id: Optional[str | Any] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Creates a signed JWT access token. Role must be supplied explicitly from DB.
    """
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode: Dict[str, Any] = {
        "iat": now,
        "exp": expire,
        "sub": str(subject),
        "role": role,
        "type": "access",
    }
    if session_id is not None:
        to_encode["sid"] = str(session_id)
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Validates JWT signature, expiration, and required claims.
    Returns payload dict or None if invalid/expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        if not payload.get("sub") or not payload.get("role"):
            return None
        if payload.get("type") not in (None, "access"):
            return None
        return payload
    except JWTError:
        return None
    except Exception:
        return None
