"""Email ingestion and retrieval routes."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.master_agent import MasterAgent
from app.api.deps import get_calendar_service, get_current_user, get_gmail_service
from app.db.models import Email, User
from app.db.session import get_db
from app.services.calendar_service import CalendarService
from app.services.gmail_service import GmailService

router = APIRouter(prefix="/emails", tags=["emails"])


@router.post("/sync")
async def sync_unread_emails(
    max_results: int = 25,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    gmail: GmailService = Depends(get_gmail_service),
    calendar: CalendarService = Depends(get_calendar_service),
):
    """
    Fetch unread emails and run each through the full agent pipeline.
    Results (emails + proposed actions) are persisted; nothing is sent/created
    without a separate explicit approval via /agents/actions/{id}/approve.
    """
    unread_ids = gmail.list_unread_message_ids(max_results=max_results)
    master = MasterAgent(db=db, gmail=gmail, calendar=calendar)

    processed = []
    for message_id in unread_ids:
        state = await master.process_email(user_id=user.id, gmail_message_id=message_id)
        processed.append(
            {
                "gmail_message_id": message_id,
                "intent": state.get("intent"),
                "priority": state.get("priority"),
                "is_spam": state.get("spam", {}).get("is_spam", False),
                "summary": state.get("summary"),
                "errors": state.get("errors", []),
            }
        )

    return {"processed_count": len(processed), "results": processed}


@router.get("/")
async def list_emails(
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Email).where(Email.user_id == user.id).order_by(Email.received_at.desc()).limit(limit)
    )
    emails = result.scalars().all()
    return [
        {
            "id": e.id,
            "sender": e.sender,
            "subject": e.subject,
            "received_at": e.received_at,
            "intent": e.intent,
            "priority": e.priority,
            "is_spam": e.is_spam,
            "sentiment": e.sentiment,
            "summary": e.summary,
        }
        for e in emails
    ]


@router.get("/{email_id}")
async def get_email(email_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Email).where(Email.id == email_id, Email.user_id == user.id))
    email = result.scalar_one_or_none()
    if not email:
        return {"error": "Email not found"}
    return {
        "id": email.id,
        "sender": email.sender,
        "subject": email.subject,
        "body": email.body,
        "received_at": email.received_at,
        "intent": email.intent,
        "priority": email.priority,
        "is_spam": email.is_spam,
        "sentiment": email.sentiment,
        "summary": email.summary,
        "suggested_reply": email.suggested_reply,
    }
