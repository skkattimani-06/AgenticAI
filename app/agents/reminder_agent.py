"""
Reminder Agent.

Detects deadlines mentioned in an email (e.g. "submit before Friday") and
generates a set of reminder offsets (1 day / 3 hours / 30 minutes before).
Proposes "create_reminder" actions for user approval.
"""

from datetime import datetime, timedelta

from app.agents.base_agent import AgentState, BaseAgent
from app.schemas.email import ReminderDraft
from app.services.llm_service import LLMService
from app.utils.helpers import truncate

_SYSTEM_PROMPT = """You are the Reminder Agent. Determine if this email contains a deadline
(e.g. "submit before Friday", "reply by end of day", "payment due 10th").
If yes, extract the deadline as an ISO 8601 datetime (assume a reasonable time of day, e.g. 23:59,
if only a date is given) and a short title describing the task.
If no deadline is present, return {"has_deadline": false}.
Return JSON with keys: has_deadline, title, deadline."""

_DEFAULT_OFFSETS = [
    timedelta(days=1),
    timedelta(hours=3),
    timedelta(minutes=30),
]


class ReminderAgent(BaseAgent):
    name = "reminder_agent"

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            user_prompt = f"Received at: {raw['received_at']}\nSubject: {raw['subject']}\nBody: {truncate(raw['body'])}"
            result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)

            if not result.get("has_deadline"):
                return state

            deadline = datetime.fromisoformat(result["deadline"])
            title = result.get("title", raw["subject"])

            reminders: list[ReminderDraft] = []
            for offset in _DEFAULT_OFFSETS:
                remind_at = deadline - offset
                if remind_at > datetime.now(remind_at.tzinfo):
                    reminders.append(ReminderDraft(title=title, remind_at=remind_at))

            state["reminders"] = [r.model_dump(mode="json") for r in reminders]

            for reminder in reminders:
                state.setdefault("proposed_actions", []).append(
                    {
                        "agent_name": self.name,
                        "action_type": "create_reminder",
                        "payload": reminder.model_dump(mode="json"),
                    }
                )
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
