"""
Email Reader Agent.

Responsible for fetching a single unread email and normalizing it into the
shared agent state. Downstream agents never talk to the Gmail API directly.
"""

from app.agents.base_agent import AgentState, BaseAgent
from app.schemas.email import RawEmail
from app.services.gmail_service import GmailService


class EmailReaderAgent(BaseAgent):
    name = "email_reader_agent"

    def __init__(self, gmail_service: GmailService) -> None:
        self._gmail = gmail_service

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            message_id = state["raw_email"]["gmail_message_id"]
            email: RawEmail = self._gmail.fetch_message(message_id)
            state["raw_email"] = email.model_dump(mode="json")
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state

    async def fetch_unread_batch(self, max_results: int = 25) -> list[RawEmail]:
        """Convenience method used by the polling scheduler / API route."""
        ids = self._gmail.list_unread_message_ids(max_results=max_results)
        return [self._gmail.fetch_message(mid) for mid in ids]
