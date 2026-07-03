"""
Agent action routes.

Every action an agent proposes (send_reply, create_event, create_reminder)
sits in the `agent_actions` table with status=PROPOSED until the user
explicitly approves or rejects it here. Approval triggers real execution
against Gmail/Calendar/Tasks.
"""

import base64
from email.mime.text import MIMEText

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_calendar_service, get_current_user, get_gmail_service
from app.core.logging import logger
from app.db.models import ActionStatus, AgentAction, Email, User
from app.db.session import get_db
from app.services.calendar_service import CalendarService
from app.services.gmail_service import GmailService

router = APIRouter(prefix="/agents/actions", tags=["agent-actions"])


@router.get("/")
async def list_pending_actions(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AgentAction)
        .join(Email, Email.id == AgentAction.email_id)
        .where(Email.user_id == user.id, AgentAction.status == ActionStatus.PROPOSED)
    )
    actions = result.scalars().all()
    return [
        {"id": a.id, "agent_name": a.agent_name, "action_type": a.action_type, "payload": a.payload}
        for a in actions
    ]


@router.post("/{action_id}/approve")
async def approve_action(
    action_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    gmail: GmailService = Depends(get_gmail_service),
    calendar: CalendarService = Depends(get_calendar_service),
):
    action = await _get_owned_action(db, action_id, user.id)

    try:
        if action.action_type == "send_reply":
            result = _execute_send_reply(gmail, action)
        elif action.action_type == "create_event":
            result = _execute_create_event(calendar, action)
        elif action.action_type == "create_reminder":
            result = {"status": "acknowledged", "note": "Persisted as Reminder row; scheduler will dispatch it."}
        else:
            raise HTTPException(400, f"Unknown action_type: {action.action_type}")

        action.status = ActionStatus.EXECUTED
        action.result = result
    except Exception as exc:  # noqa: BLE001
        logger.error(f"Failed to execute action {action_id}: {exc}")
        action.status = ActionStatus.FAILED
        action.result = {"error": str(exc)}
        raise HTTPException(500, f"Action execution failed: {exc}") from exc
    finally:
        await db.commit()

    return {"id": action.id, "status": action.status, "result": action.result}


@router.post("/{action_id}/reject")
async def reject_action(action_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    action = await _get_owned_action(db, action_id, user.id)
    action.status = ActionStatus.REJECTED
    await db.commit()
    return {"id": action.id, "status": action.status}


async def _get_owned_action(db: AsyncSession, action_id: str, user_id: str) -> AgentAction:
    result = await db.execute(
        select(AgentAction)
        .join(Email, Email.id == AgentAction.email_id)
        .where(AgentAction.id == action_id, Email.user_id == user_id)
    )
    action = result.scalar_one_or_none()
    if not action:
        raise HTTPException(404, "Action not found")
    if action.status != ActionStatus.PROPOSED:
        raise HTTPException(400, f"Action already resolved with status: {action.status}")
    return action


def _execute_send_reply(gmail: GmailService, action: AgentAction) -> dict:
    payload = action.payload
    mime = MIMEText(payload["body"])
    mime["subject"] = payload["subject"]
    raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()
    return gmail.send_message(raw)


def _execute_create_event(calendar: CalendarService, action: AgentAction) -> dict:
    payload = action.payload
    from datetime import datetime

    return calendar.create_event(
        title=payload["title"],
        start_time=datetime.fromisoformat(payload["start_time"]),
        end_time=datetime.fromisoformat(payload["end_time"]),
        location=payload.get("location"),
        participants=payload.get("participants"),
    )
