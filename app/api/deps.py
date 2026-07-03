"""FastAPI dependencies: current authenticated user, Google service clients."""

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_session_token
from app.db.models import User
from app.db.session import get_db
from app.services.auth_service import credentials_from_user
from app.services.calendar_service import CalendarService
from app.services.gmail_service import GmailService


async def get_current_user(
    session_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not session_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    payload = decode_session_token(session_token)
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")

    result = await db.execute(select(User).where(User.id == payload["sub"]))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


def get_gmail_service(user: User = Depends(get_current_user)) -> GmailService:
    credentials = credentials_from_user(user)
    return GmailService(credentials)


def get_calendar_service(user: User = Depends(get_current_user)) -> CalendarService:
    credentials = credentials_from_user(user)
    return CalendarService(credentials)
