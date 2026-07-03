"""
Spam Detection Agent.

Runs a lightweight heuristic pass first (cheap, deterministic), then falls
back to the LLM only for ambiguous cases — this keeps token usage low.
"""

import re

from app.agents.base_agent import AgentState, BaseAgent
from app.schemas.email import SpamResult
from app.services.llm_service import LLMService

_SPAM_KEYWORDS = re.compile(
    r"\b(win a prize|click here now|100% free|act now|congratulations you|"
    r"crypto giveaway|verify your account immediately|urgent wire transfer)\b",
    re.IGNORECASE,
)

_SYSTEM_PROMPT = """You are the Spam Detection Agent. Determine whether an email is spam/phishing
based on its sender, subject, and body. Return JSON with keys: is_spam (bool), confidence (0-1 float)."""


class SpamDetectionAgent(BaseAgent):
    name = "spam_detection_agent"

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            text = f"{raw['subject']} {raw['body']}"

            if _SPAM_KEYWORDS.search(text):
                spam = SpamResult(is_spam=True, confidence=0.9)
            else:
                user_prompt = f"Sender: {raw['sender']}\nSubject: {raw['subject']}\nBody: {raw['body'][:2000]}"
                result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)
                spam = SpamResult(
                    is_spam=bool(result.get("is_spam", False)),
                    confidence=float(result.get("confidence", 0.5)),
                )

            state["spam"] = spam.model_dump(mode="json")
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
