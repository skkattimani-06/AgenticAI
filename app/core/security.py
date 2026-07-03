"""
Security utilities.

- Encrypts/decrypts OAuth tokens at rest using Fernet (symmetric encryption).
- Issues/validates short-lived JWT session tokens for the frontend.

Never log decrypted tokens or JWT secrets.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from cryptography.fernet import Fernet
from jose import JWTError, jwt

from app.core.config import settings

_fernet = Fernet(settings.FERNET_KEY.encode())

JWT_ALGORITHM = "HS256"
JWT_EXPIRY_MINUTES = 60 * 24  # 24h session


def encrypt_token(raw_token: str) -> str:
    """Encrypt an OAuth token before persisting it to the database."""
    return _fernet.encrypt(raw_token.encode()).decode()


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt an OAuth token retrieved from the database."""
    return _fernet.decrypt(encrypted_token.encode()).decode()


def create_session_token(user_id: str) -> str:
    """Create a signed JWT representing an authenticated user session."""
    payload: Dict[str, Any] = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRY_MINUTES),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.APP_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_session_token(token: str) -> Dict[str, Any] | None:
    """Decode and validate a JWT session token. Returns None if invalid/expired."""
    try:
        return jwt.decode(token, settings.APP_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except JWTError:
        return None


def generate_fernet_key() -> str:
    """Utility to generate a new Fernet key (run once, store in .env as FERNET_KEY)."""
    return Fernet.generate_key().decode()
