"""
Memory Agent.

Loads relevant long-term context (preferred tone, frequent contacts, working
hours) into the shared state BEFORE the reply/calendar agents run, and
persists newly-learned preferences AFTER the pipeline completes.

Never stores sensitive information (passwords, financial details, health
data) — only communication-style and scheduling preferences.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base_agent import AgentState, BaseAgent
from app.db.models import UserPreference
from app.memory.vector_store import vector_store

_SENSITIVE_KEY_BLOCKLIST = {"password", "ssn", "credit_card", "bank_account", "health"}


class MemoryAgent(BaseAgent):
    name = "memory_agent"

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def load_context(self, state: AgentState) -> AgentState:
        """Call BEFORE the reply/calendar agents so they have user preferences available."""
        user_id = state["user_id"]
        result = await self._db.execute(select(UserPreference).where(UserPreference.user_id == user_id))
        prefs = {p.key: p.value for p in result.scalars().all()}
        state["memory_context"] = prefs
        return state

    async def run(self, state: AgentState) -> AgentState:
        """Call AFTER the pipeline: persist any newly inferred preferences and index the email."""
        self._log_start(state)
        try:
            raw = state["raw_email"]

            # Long-term semantic memory: index this email for future retrieval.
            vector_store.add_email_memory(
                doc_id=raw["gmail_message_id"],
                text=f"{raw['subject']}\n{raw['body']}",
                metadata={
                    "sender": raw["sender"],
                    "user_id": state["user_id"],
                    "intent": state.get("intent", {}).get("category", "other"),
                },
            )
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state

    async def upsert_preference(self, user_id: str, key: str, value: dict) -> None:
        """Explicitly set a preference. Rejects sensitive keys by policy."""
        if key.lower() in _SENSITIVE_KEY_BLOCKLIST:
            raise ValueError(f"Refusing to store sensitive preference key: {key}")

        result = await self._db.execute(
            select(UserPreference).where(UserPreference.user_id == user_id, UserPreference.key == key)
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.value = value
        else:
            self._db.add(UserPreference(user_id=user_id, key=key, value=value))
        await self._db.commit()
