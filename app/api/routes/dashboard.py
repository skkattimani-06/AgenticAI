"""Dashboard routes: inbox summary and daily briefing generation."""

from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import Email, Reminder, User
from app.db.session import get_db
from app.schemas.email import InboxSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=InboxSummary)
async def inbox_summary(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    result = await db.execute(select(Email).where(Email.user_id == user.id, Email.received_at >= since))
    emails = result.scalars().all()

    categories = Counter(e.intent.value if e.intent else "other" for e in emails)
    urgent = sum(1 for e in emails if e.priority and e.priority.value == "urgent")
    high = sum(1 for e in emails if e.priority and e.priority.value == "high")

    headline = (
        f"You received {len(emails)} emails. "
        f"{urgent} require immediate action. "
        f"{high} are high priority."
    )

    return InboxSummary(
        total_emails=len(emails),
        urgent_count=urgent,
        high_priority_count=high,
        categories=dict(categories),
        headline=headline,
    )


@router.get("/briefing")
async def daily_briefing(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)

    emails_result = await db.execute(
        select(Email).where(
            Email.user_id == user.id,
            Email.received_at >= today_start,
            Email.received_at < today_end,
        )
    )
    emails = emails_result.scalars().all()
    important = [e for e in emails if e.priority and e.priority.value in ("high", "urgent")]

    reminders_result = await db.execute(
        select(Reminder).where(Reminder.remind_at >= today_start, Reminder.remind_at < today_end)
    )
    reminders = reminders_result.scalars().all()

    narrative = (
        f"Good morning. You have {len(important)} important emails today and "
        f"{len(reminders)} deadlines to track."
    )

    return {
        "date": today_start,
        "important_emails": [{"id": e.id, "subject": e.subject, "priority": e.priority} for e in important],
        "deadlines_today": [{"title": r.title, "remind_at": r.remind_at} for r in reminders],
        "narrative": narrative,
    }
