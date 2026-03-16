"""
Tests for the WorkflowAgent.
OpenAI calls are fully mocked — no API key needed, no cost.
"""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import WorkflowAgent
from models import TriggerEvent


# ─── Helpers ──────────────────────────────────────────────────────────────────

def make_event(workflow_id="email_to_crm_meeting", **data):
    return TriggerEvent(
        workflow_id=workflow_id,
        data={
            "from": "john@acme.com",
            "subject": "Interested in your platform",
            "body": "Hi, can we schedule a call?",
            **data
        }
    )


def mock_openai_text_response(text: str):
    """Simulate a final text response from OpenAI (no tool calls)."""
    message = MagicMock()
    message.content = text
    message.tool_calls = None
    message.model_dump = MagicMock(return_value={"role": "assistant", "content": text})

    choice = MagicMock()
    choice.message = message
    choice.finish_reason = "stop"

    response = MagicMock()
    response.choices = [choice]
    return response


def mock_openai_tool_call_response(tool_name: str, args: dict, tool_call_id="call_123"):
    """Simulate OpenAI responding with a tool call."""
    tool_call = MagicMock()
    tool_call.id = tool_call_id
    tool_call.function.name = tool_name
    tool_call.function.arguments = json.dumps(args)

    message = MagicMock()
    message.content = None
    message.tool_calls = [tool_call]
    message.model_dump = MagicMock(return_value={
        "role": "assistant",
        "tool_calls": [{"id": tool_call_id, "function": {"name": tool_name, "arguments": json.dumps(args)}}]
    })

    choice = MagicMock()
    choice.message = message
    choice.finish_reason = "tool_calls"

    response = MagicMock()
    response.choices = [choice]
    return response


# ─── Agent initialization ─────────────────────────────────────────────────────

def test_agent_initializes_correctly():
    agent = WorkflowAgent(run_id="test-123")
    assert agent.run_id == "test-123"
    assert agent.step_taken == []
    assert agent.messages == []


# ─── Agent events ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agent_yields_start_event():
    agent = WorkflowAgent(run_id="test-123")
    event = make_event()

    # Mock OpenAI to immediately return a text response
    with patch.object(agent.client.chat.completions, "create", new=AsyncMock(
        return_value=mock_openai_text_response("Workflow completed.")
    )):
        events = [e async for e in agent.run(event)]

    first = events[0]
    assert first["type"] == "start"
    assert first["run_id"] == "test-123"


@pytest.mark.asyncio
async def test_agent_yields_complete_event():
    agent = WorkflowAgent(run_id="test-123")
    event = make_event()

    with patch.object(agent.client.chat.completions, "create", new=AsyncMock(
        return_value=mock_openai_text_response("All done.")
    )):
        events = [e async for e in agent.run(event)]

    types = [e["type"] for e in events]
    assert "complete" in types


@pytest.mark.asyncio
async def test_agent_yields_tool_call_event():
    agent = WorkflowAgent(run_id="test-456")
    event = make_event()

    # First call → tool call, second call → text response (finish)
    tool_response = mock_openai_tool_call_response(
        "parse_email_intent",
        {"from_email": "john@acme.com", "subject": "Test", "body": "Hi"}
    )
    text_response = mock_openai_text_response("Done.")

    with patch.object(agent.client.chat.completions, "create", new=AsyncMock(
        side_effect=[tool_response, text_response]
    )):
        events = [e async for e in agent.run(event)]

    types = [e["type"] for e in events]
    assert "tool_call" in types
    assert "tool_result" in types


@pytest.mark.asyncio
async def test_agent_records_steps_taken():
    agent = WorkflowAgent(run_id="test-789")
    event = make_event()

    tool_response = mock_openai_tool_call_response(
        "create_crm_lead",
        {"name": "John", "email": "john@acme.com", "source": "email"}
    )
    text_response = mock_openai_text_response("Lead created.")

    with patch.object(agent.client.chat.completions, "create", new=AsyncMock(
        side_effect=[tool_response, text_response]
    )):
        events = [e async for e in agent.run(event)]

    assert len(agent.step_taken) == 1
    assert agent.step_taken[0]["tool"] == "create_crm_lead"


@pytest.mark.asyncio
async def test_agent_all_events_have_run_id():
    agent = WorkflowAgent(run_id="test-999")
    event = make_event()

    with patch.object(agent.client.chat.completions, "create", new=AsyncMock(
        return_value=mock_openai_text_response("Done.")
    )):
        events = [e async for e in agent.run(event)]

    for e in events:
        assert e["run_id"] == "test-999"


@pytest.mark.asyncio
async def test_agent_all_events_have_timestamp():
    agent = WorkflowAgent(run_id="test-ts")
    event = make_event()

    with patch.object(agent.client.chat.completions, "create", new=AsyncMock(
        return_value=mock_openai_text_response("Done.")
    )):
        events = [e async for e in agent.run(event)]

    for e in events:
        assert "timestamp" in e