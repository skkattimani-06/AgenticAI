"""
Sentiment (Emotion Detection) Agent.

Determines the emotional tone of the sender so the Reply Generator Agent
can adapt its tone accordingly (e.g. more empathetic for frustrated senders).
"""

from app.agents.base_agent import AgentState, BaseAgent
from app.schemas.email import SentimentResult
from app.services.llm_service import LLMService

_SYSTEM_PROMPT = """You are the Emotion Detection Agent. Determine the sender's emotional tone
from this email: happy, angry, frustrated, urgent, excited, or neutral.
Return JSON with keys: sentiment, confidence (0-1 float)."""


class SentimentAgent(BaseAgent):
    name = "sentiment_agent"

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            user_prompt = f"Subject: {raw['subject']}\nBody: {raw['body'][:2000]}"
            result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)

            sentiment = SentimentResult(
                sentiment=result.get("sentiment", "neutral"),
                confidence=float(result.get("confidence", 0.5)),
            )
            state["sentiment"] = sentiment.model_dump(mode="json")
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
