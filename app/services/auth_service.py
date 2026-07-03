"""
Google OAuth2 flow handling.

Generates the consent URL, exchanges the auth code for tokens, and
reconstructs `Credentials` objects from encrypted tokens stored in the DB.
"""

from datetime import datetime, timezone

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from app.core.config import settings
from app.core.security import decrypt_token, encrypt_token
from app.db.models import User
from app.utils.exceptions import AuthError

_CLIENT_CONFIG = {
    "web": {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}


def build_flow() -> Flow:
    return Flow.from_client_config(
        _CLIENT_CONFIG,
        scopes=settings.google_scopes_list,
        redirect_uri=settings.GOOGLE_REDIRECT_URI,
    )


def get_authorization_url() -> tuple[str, str]:
    """Returns (authorization_url, state) to redirect the user to Google's consent screen."""
    flow = build_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return auth_url, state


def exchange_code_for_tokens(code: str) -> Credentials:
    flow = build_flow()
    try:
        flow.fetch_token(code=code)
    except Exception as exc:  # noqa: BLE001
        raise AuthError(f"Failed to exchange authorization code: {exc}") from exc
    return flow.credentials


def credentials_from_user(user: User) -> Credentials:
    """Reconstruct Google Credentials from a User row's encrypted tokens."""
    if not user.encrypted_access_token or not user.encrypted_refresh_token:
        raise AuthError("User has no stored Google credentials. Re-authentication required.")

    return Credentials(
        token=decrypt_token(user.encrypted_access_token),
        refresh_token=decrypt_token(user.encrypted_refresh_token),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=settings.google_scopes_list,
    )


def tokens_to_user_fields(credentials: Credentials) -> dict:
    """Prepare encrypted token fields ready to persist on a User row."""
    return {
        "encrypted_access_token": encrypt_token(credentials.token),
        "encrypted_refresh_token": encrypt_token(credentials.refresh_token) if credentials.refresh_token else None,
        "token_expiry": credentials.expiry.replace(tzinfo=timezone.utc) if credentials.expiry else None,
    }
