"""
Reply Generator Agent.

Drafts a reply in the user's preferred tone (from long-term memory) or a
sensible default. The draft is ALWAYS proposed as an AgentAction requiring
explicit user approval before sending — this agent never sends email itself.
"""

from app.agents.base_agent import AgentState, BaseAgent
from app.schemas.email import ReplyDraft
from app.services.llm_service import LLMService
from app.utils.helpers import truncate

_SYSTEM_PROMPT = """You are the Reply Generator Agent. Draft a professional email reply.
Use the requested tone. Include a greeting, body, and closing signature placeholder "[Your Name]".
Return JSON with keys: subject, body."""


class ReplyGeneratorAgent(BaseAgent):
    name = "reply_generator_agent"

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        self._log_start(state)
        try:
            raw = state["raw_email"]
            spam = state.get("spam", {})
            if spam.get("is_spam"):
                return state  # never draft replies to spam

            preferred_tone = state.get("memory_context", {}).get("reply_tone", "professional")
            sentiment = state.get("sentiment", {}).get("sentiment", "neutral")

            user_prompt = (
                f"Preferred tone: {preferred_tone}\n"
                f"Sender sentiment: {sentiment}\n"
                f"Original subject: {raw['subject']}\n"
                f"Original body: {truncate(raw['body'])}\n\n"
                "Write a reply that directly addresses the sender's request."
            )
            result = await self._llm.complete_json(_SYSTEM_PROMPT, user_prompt)

            draft = ReplyDraft(
                tone=preferred_tone,
                subject=result.get("subject", f"Re: {raw['subject']}"),
                body=result.get("body", ""),
            )
            state["reply_draft"] = draft.model_dump(mode="json")

            state.setdefault("proposed_actions", []).append(
                {
                    "agent_name": self.name,
                    "action_type": "send_reply",
                    "payload": draft.model_dump(mode="json"),
                }
            )
        except Exception as exc:  # noqa: BLE001
            return self._record_error(state, exc)
        return state
