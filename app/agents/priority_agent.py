"""
Priority Agent.

Combines deterministic signals (keywords, detected intent, sender history)
with LLM reasoning to assign a final priority level: low, medium, high, urgent.
"""

import re

from app.agents.base_agent import AgentState, BaseAgent
from app.db.models import Priority
from app.schemas.email import PriorityResult
from app.services.llm_service import LLMService
from app.utils.helpers import truncate

_URGENT_KEYWORDS = re.compile(
    r"\b(emergency|urgent|asap|immediately|interview tomorrow|deadline today|final notice)\b",
    re.IGNORECASE,
)
_HIGH_INTENTS = {"interview", "internship", "assignment", "emergency", "meeting"}
_LOW_INTENTS = {"newsletter", "promotion", "shopping", "spam", "social"}

_SYSTEM_PROMPT = """You are the Priority Agent. Given an email's intent category, sender, subject,
and body, assign a priority: low, medium, high, or urgent. Consider deadlines, keywords, and the
nature of the request. Return JSON with keys: level, reasoning, detected_deadline (ISO 8601 string or null)."""


class PriorityAgent(BaseAgent):
    name = "priority_agent"

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            intent_category = state.get("intent", {}).get("category", "other")
            text = f"{raw['subject']} {raw['body']}"

            # Fast deterministic pre-check for the clearest cases.
            if _URGENT_KEYWORDS.search(text):
                priority = PriorityResult(level=Priority.URGENT, reasoning="Matched urgent keyword pattern.")
            elif intent_category in _LOW_INTENTS:
                priority = PriorityResult(level=Priority.LOW, reasoning=f"Low-priority intent category: {intent_category}.")
            else:
                user_prompt = (
                    f"Intent category: {intent_category}\n"
                    f"Sender: {raw['sender']}\n"
                    f"Subject: {raw['subject']}\n"
                    f"Body: {truncate(raw['body'])}"
                )
                result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)
                level_str = result.get("level", "medium").lower()
                if level_str not in Priority._value2member_map_:
                    level_str = "medium"

                deadline = result.get("detected_deadline")
                priority = PriorityResult(
                    level=Priority(level_str),
                    reasoning=result.get("reasoning", ""),
                    detected_deadline=deadline if deadline else None,
                )

            state["priority"] = priority.model_dump(mode="json")
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
