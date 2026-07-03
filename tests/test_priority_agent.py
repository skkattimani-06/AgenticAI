"""Unit tests for PriorityAgent."""

import pytest

from app.agents.priority_agent import PriorityAgent


@pytest.mark.asyncio
async def test_urgent_keyword_short_circuits_llm_call(mock_llm, sample_raw_email):
    sample_raw_email["subject"] = "URGENT: interview tomorrow"
    state = {"raw_email": sample_raw_email, "intent": {"category": "interview"}}

    agent = PriorityAgent(mock_llm)
    result_state = await agent.run(state)

    assert result_state["priority"]["level"] == "urgent"
    mock_llm.complete_json.assert_not_called()


@pytest.mark.asyncio
async def test_low_priority_intent_short_circuits_llm_call(mock_llm, sample_raw_email):
    sample_raw_email["subject"] = "50% off your favorite items!"
    state = {"raw_email": sample_raw_email, "intent": {"category": "promotion"}}

    agent = PriorityAgent(mock_llm)
    result_state = await agent.run(state)

    assert result_state["priority"]["level"] == "low"
    mock_llm.complete_json.assert_not_called()


@pytest.mark.asyncio
async def test_ambiguous_email_falls_back_to_llm(mock_llm, sample_raw_email):
    state = {"raw_email": sample_raw_email, "intent": {"category": "assignment"}}
    mock_llm.complete_json.return_value = {
        "level": "high",
        "reasoning": "Deadline mentioned.",
        "detected_deadline": None,
    }

    agent = PriorityAgent(mock_llm)
    result_state = await agent.run(state)

    assert result_state["priority"]["level"] == "high"
    mock_llm.complete_json.assert_called_once()


@pytest.mark.asyncio
async def test_invalid_llm_level_falls_back_to_medium(mock_llm, sample_raw_email):
    state = {"raw_email": sample_raw_email, "intent": {"category": "college"}}
    mock_llm.complete_json.return_value = {"level": "not_a_real_level", "reasoning": "unclear"}

    agent = PriorityAgent(mock_llm)
    result_state = await agent.run(state)

    assert result_state["priority"]["level"] == "medium"
