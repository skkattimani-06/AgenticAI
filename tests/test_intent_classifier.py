"""Unit tests for IntentClassifierAgent."""

import pytest

from app.agents.intent_classifier_agent import IntentClassifierAgent


@pytest.mark.asyncio
async def test_classifies_known_category(mock_llm, sample_raw_email):
    mock_llm.complete_json.return_value = {
        "category": "assignment",
        "confidence": 0.92,
        "reasoning": "Mentions a deadline for coursework.",
    }
    agent = IntentClassifierAgent(mock_llm)
    state = {"raw_email": sample_raw_email}

    result_state = await agent.run(state)

    assert result_state["intent"]["category"] == "assignment"
    assert result_state["intent"]["confidence"] == 0.92


@pytest.mark.asyncio
async def test_unknown_category_falls_back_to_other(mock_llm, sample_raw_email):
    mock_llm.complete_json.return_value = {
        "category": "not_a_real_category",
        "confidence": 0.4,
        "reasoning": "Unclear.",
    }
    agent = IntentClassifierAgent(mock_llm)
    state = {"raw_email": sample_raw_email}

    result_state = await agent.run(state)

    assert result_state["intent"]["category"] == "other"


@pytest.mark.asyncio
async def test_llm_failure_is_recorded_as_error(mock_llm, sample_raw_email):
    mock_llm.complete_json.side_effect = RuntimeError("provider timeout")
    agent = IntentClassifierAgent(mock_llm)
    state = {"raw_email": sample_raw_email}

    result_state = await agent.run(state)

    assert "intent" not in result_state
    assert any("provider timeout" in e for e in result_state["errors"])
