"""
Base agent interface.

Every agent implements `run(state) -> state`, mutating/enriching a shared
`AgentState` dict as it passes through the LangGraph pipeline. This keeps
agents composable and independently testable.
"""

from abc import ABC, abstractmethod
from typing import Any, TypedDict

from app.core.logging import logger


class AgentState(TypedDict, total=False):
    """Shared state object threaded through the agent graph."""

    user_id: str
    raw_email: dict[str, Any]
    intent: dict[str, Any]
    priority: dict[str, Any]
    spam: dict[str, Any]
    sentiment: dict[str, Any]
    summary: str
    reply_draft: dict[str, Any]
    meeting: dict[str, Any]
    reminders: list[dict[str, Any]]
    memory_context: dict[str, Any]
    proposed_actions: list[dict[str, Any]]
    errors: list[str]


class BaseAgent(ABC):
    """All concrete agents subclass this and implement `run`."""

    name: str = "base_agent"

    @abstractmethod
    async def run(self, state: AgentState) -> AgentState:
        """Process the shared state and return the (mutated) state."""
        raise NotImplementedError

    def _log_start(self, state: AgentState) -> None:
        logger.info(f"[{self.name}] starting | thread={state.get('raw_email', {}).get('thread_id')}")

    def _record_error(self, state: AgentState, error: Exception) -> AgentState:
        logger.error(f"[{self.name}] failed: {error}")
        state.setdefault("errors", []).append(f"{self.name}: {error}")
        return state
