"""
Master Agent.

The top-level orchestrator. Given a raw Gmail message ID, it:
  1. Loads memory context
  2. Runs the full LangGraph pipeline
  3. Persists the enriched Email row + proposed AgentActions to Postgres
  4. Returns the final EmailAnalysis to the caller (API layer)

This is the single entry point the API/routes should call — never invoke
individual agents directly from a route handler.
"""

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base_agent import AgentState
from app.agents.calendar_agent import CalendarAgent
from app.agents.email_reader_agent import EmailReaderAgent
from app.agents.graph import build_email_pipeline
from app.agents.intent_classifier_agent import IntentClassifierAgent
from app.agents.memory_agent import MemoryAgent
from app.agents.notification_agent import NotificationAgent
from app.agents.priority_agent import PriorityAgent
from app.agents.reminder_agent import ReminderAgent
from app.agents.reply_generator_agent import ReplyGeneratorAgent
from app.agents.sentiment_agent import SentimentAgent
from app.agents.spam_detection_agent import SpamDetectionAgent
from app.core.logging import logger
from app.db.models import ActionStatus, AgentAction, Email
from app.services.calendar_service import CalendarService
from app.services.gmail_service import GmailService
from app.services.llm_service import llm_service


class MasterAgent:
    def __init__(self, db: AsyncSession, gmail: GmailService, calendar: CalendarService | None = None) -> None:
        self._db = db
        self._memory_agent = MemoryAgent(db)

        self._pipeline = build_email_pipeline(
            email_reader=EmailReaderAgent(gmail),
            intent_classifier=IntentClassifierAgent(llm_service),
            spam_detector=SpamDetectionAgent(llm_service),
            priority_agent=PriorityAgent(llm_service),
            sentiment_agent=SentimentAgent(llm_service),
            notification_agent=NotificationAgent(llm_service),
            reply_generator=ReplyGeneratorAgent(llm_service),
            calendar_agent=CalendarAgent(llm_service, calendar),
            reminder_agent=ReminderAgent(llm_service),
            memory_agent=self._memory_agent,
        )

    async def process_email(self, user_id: str, gmail_message_id: str) -> AgentState:
        logger.info(f"[master_agent] processing email {gmail_message_id} for user {user_id}")

        initial_state: AgentState = {
            "user_id": user_id,
            "raw_email": {"gmail_message_id": gmail_message_id},
            "proposed_actions": [],
            "errors": [],
        }
        initial_state = await self._memory_agent.load_context(initial_state)

        final_state: AgentState = await self._pipeline.ainvoke(initial_state)

        await self._persist(user_id, final_state)
        return final_state

    async def _persist(self, user_id: str, state: AgentState) -> None:
        raw = state["raw_email"]

        email_row = Email(
            user_id=user_id,
            gmail_message_id=raw["gmail_message_id"],
            thread_id=raw["thread_id"],
            sender=raw["sender"],
            subject=raw["subject"],
            body=raw["body"],
            received_at=datetime.fromisoformat(raw["received_at"]),
            attachments=raw.get("attachments", []),
            intent=state.get("intent", {}).get("category"),
            priority=state.get("priority", {}).get("level"),
            is_spam=state.get("spam", {}).get("is_spam", False),
            sentiment=state.get("sentiment", {}).get("sentiment"),
            summary=state.get("summary"),
            suggested_reply=state.get("reply_draft", {}).get("body") if state.get("reply_draft") else None,
        )
        self._db.add(email_row)
        await self._db.flush()  # get email_row.id before creating dependent actions

        for action in state.get("proposed_actions", []):
            self._db.add(
                AgentAction(
                    email_id=email_row.id,
                    agent_name=action["agent_name"],
                    action_type=action["action_type"],
                    payload=action["payload"],
                    status=ActionStatus.PROPOSED,
                )
            )

        await self._db.commit()
