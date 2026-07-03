"""
Calendar Agent.

Detects meeting requests inside an email body, extracts structured details
via the LLM, checks for calendar conflicts, and proposes a "create_event"
action (never creates the event directly — requires user approval).
"""

from datetime import datetime, timedelta

from app.agents.base_agent import AgentState, BaseAgent
from app.schemas.email import MeetingDetails
from app.services.calendar_service import CalendarService
from app.services.llm_service import LLMService
from app.utils.helpers import truncate

_SYSTEM_PROMPT = """You are the Calendar Agent. Determine if this email describes or requests a meeting.
If yes, extract: title, start_time (ISO 8601, assume the email's stated timezone or UTC if unclear),
duration_minutes (default 30 if unspecified), location (or null), participants (list of emails, may be empty).
If no meeting is present, return {"has_meeting": false}.
Return JSON with keys: has_meeting, title, start_time, duration_minutes, location, participants."""


class CalendarAgent(BaseAgent):
    name = "calendar_agent"

    def __init__(self, llm: LLMService, calendar_service: CalendarService | None = None) -> None:
        self._llm = llm
        self._calendar = calendar_service  # optional: only needed for conflict checks

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            user_prompt = f"Received at: {raw['received_at']}\nSubject: {raw['subject']}\nBody: {truncate(raw['body'])}"
            result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)

            if not result.get("has_meeting"):
                return state

            start_time = datetime.fromisoformat(result["start_time"])
            duration = int(result.get("duration_minutes", 30))
            end_time = start_time + timedelta(minutes=duration)

            has_conflict = False
            suggested_alt = None
            if self._calendar is not None:
                conflicts = self._calendar.find_conflicts(start_time, end_time)
                has_conflict = len(conflicts) > 0
                if has_conflict:
                    suggested_alt = self._calendar.suggest_alternative_slot(start_time, duration)

            meeting = MeetingDetails(
                title=result.get("title", raw["subject"]),
                start_time=start_time,
                end_time=end_time,
                location=result.get("location"),
                participants=result.get("participants", []),
                has_conflict=has_conflict,
                suggested_alternative=suggested_alt,
            )
            state["meeting"] = meeting.model_dump(mode="json")

            state.setdefault("proposed_actions", []).append(
                {
                    "agent_name": self.name,
                    "action_type": "create_event",
                    "payload": meeting.model_dump(mode="json"),
                }
            )
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
