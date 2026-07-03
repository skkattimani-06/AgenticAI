"""
Intent Classifier Agent.

Uses the LLM to classify an email into one of the predefined categories,
with a confidence score and short reasoning for auditability.
"""

from app.agents.base_agent import AgentState, BaseAgent
from app.db.models import IntentCategory
from app.schemas.email import IntentResult
from app.services.llm_service import LLMService
from app.utils.helpers import truncate

_SYSTEM_PROMPT = """You are the Intent Classifier Agent inside an autonomous email assistant.
Classify the email into exactly one category from this list:
internship, interview, college, meeting, assignment, personal, finance, shopping,
travel, spam, social, promotion, newsletter, emergency, other.

Return JSON with keys: category, confidence (0-1 float), reasoning (one short sentence)."""


class IntentClassifierAgent(BaseAgent):
    name = "intent_classifier_agent"

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            user_prompt = (
                f"Sender: {raw['sender']}\n"
                f"Subject: {raw['subject']}\n"
                f"Body: {truncate(raw['body'])}"
            )
            result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)

            category_str = result.get("category", "other").lower()
            if category_str not in IntentCategory._value2member_map_:
                category_str = "other"

            intent = IntentResult(
                category=IntentCategory(category_str),
                confidence=float(result.get("confidence", 0.5)),
                reasoning=result.get("reasoning", ""),
            )
            state["intent"] = intent.model_dump(mode="json")
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
