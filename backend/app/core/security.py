"""Password hashing and JWT authentication utilities."""

from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import time
from typing import Any
from uuid import uuid4

import bcrypt
from cryptography.fernet import Fernet, InvalidToken as FernetInvalidToken
import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings


class TokenValidationError(Exception):
    """Raised when an access token is missing, malformed, or expired."""


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt with an auto-generated salt."""
    password_bytes = plain_password.encode("utf-8")
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


def create_access_token(
    subject: str,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Generate a signed JWT access token carrying subject user ID and role."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate signature and expiration of a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "role"]},
        )
        return payload
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired authentication token.") from exc


def _derive_fernet() -> Fernet:
    settings = get_settings()
    digest = hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    """Encrypt OAuth tokens at rest before storing in PostgreSQL."""
    return _derive_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt stored OAuth tokens for server-side YouTube API calls."""
    try:
        return _derive_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except FernetInvalidToken as exc:
        raise TokenValidationError("Stored OAuth credential could not be decrypted.") from exc


def create_oauth_state_token(user_id: str) -> str:
    """Create a short-lived signed OAuth state token preventing CSRF on callbacks."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "purpose": "youtube_oauth",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
        "nonce": str(uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_oauth_state_token(state_token: str) -> str:
    """Validate OAuth state token and return the initiating user UUID string."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            state_token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "purpose"]},
        )
        if payload.get("purpose") != "youtube_oauth":
            raise TokenValidationError("Invalid OAuth state token purpose.")
        return str(payload["sub"])
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired YouTube OAuth state token.") from exc


def sign_local_media_token(
    object_path: str,
    expires_ts: int,
    *,
    secret_key: str | None = None,
) -> str:
    """Create a short-lived HMAC-SHA256 signature for serving local-disk fallback assets."""
    key = (secret_key or get_settings().jwt_secret_key).encode("utf-8")
    normalized = object_path.lstrip("/")
    msg = f"{normalized}:{expires_ts}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_local_media_token(
    object_path: str,
    expires_ts: int,
    signature: str,
    *,
    secret_key: str | None = None,
) -> bool:
    """Verify expiration and HMAC-SHA256 signature of a local media asset URL."""
    if expires_ts < int(time.time()):
        return False
    expected = sign_local_media_token(object_path, expires_ts, secret_key=secret_key)
    return hmac.compare_digest(expected, signature)

