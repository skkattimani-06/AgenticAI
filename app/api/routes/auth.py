"""Google OAuth2 login routes."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import RedirectResponse

from app.core.security import create_session_token
from app.db.models import User
from app.db.session import get_db
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google/login")
async def google_login():
    auth_url, state = auth_service.get_authorization_url()
    response = RedirectResponse(auth_url)
    response.set_cookie("oauth_state", state, httponly=True, max_age=600)
    return response


@router.get("/google/callback")
async def google_callback(code: str, response: Response, db: AsyncSession = Depends(get_db)):
    credentials = auth_service.exchange_code_for_tokens(code)

    # Fetch the user's email address via the People API / ID token in production;
    # simplified here by decoding the id_token claims already present on credentials.
    import jwt as pyjwt  # local import: only needed for decoding Google's id_token

    id_info = pyjwt.decode(credentials.id_token, options={"verify_signature": False}) if credentials.id_token else {}
    email = id_info.get("email", "unknown@example.com")
    full_name = id_info.get("name")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    token_fields = auth_service.tokens_to_user_fields(credentials)

    if user:
        for key, value in token_fields.items():
            setattr(user, key, value)
    else:
        user = User(email=email, full_name=full_name, **token_fields)
        db.add(user)

    await db.commit()
    await db.refresh(user)

    session_token = create_session_token(user.id)
    redirect = RedirectResponse(url="/dashboard")
    redirect.set_cookie("session_token", session_token, httponly=True, max_age=60 * 60 * 24)
    return redirect


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("session_token")
    return {"message": "Logged out"}
