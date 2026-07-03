"""Shared pytest fixtures."""

from unittest.mock import AsyncMock

import pytest

from app.services.llm_service import LLMService


@pytest.fixture
def mock_llm() -> AsyncMock:
    """A mock LLMService with complete_json patched to return controllable JSON."""
    mock = AsyncMock(spec=LLMService)
    return mock


@pytest.fixture
def sample_raw_email() -> dict:
    return {
        "gmail_message_id": "msg_123",
        "thread_id": "thread_123",
        "sender": "professor@university.edu",
        "subject": "Assignment deadline reminder",
        "body": "Please submit your assignment before Friday 5 PM.",
        "received_at": "2026-07-01T10:00:00+00:00",
        "attachments": [],
    }
