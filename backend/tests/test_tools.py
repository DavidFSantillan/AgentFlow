"""
Tests for tool executors.
These run against the simulated API handlers — no real API keys needed.
"""

import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import execute_tool, TOOLS


# ─── Tool schema ──────────────────────────────────────────────────────────────

def test_tools_list_is_not_empty():
    assert len(TOOLS) > 0


def test_each_tool_has_required_fields():
    for tool in TOOLS:
        assert tool["type"] == "function"
        assert "function" in tool
        assert "name" in tool["function"]
        assert "description" in tool["function"]
        assert "parameters" in tool["function"]


def test_tool_names_are_unique():
    names = [t["function"]["name"] for t in TOOLS]
    assert len(names) == len(set(names))


# ─── parse_email_intent ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_parse_email_intent_returns_intent():
    result = await execute_tool("parse_email_intent", {
        "from_email": "john@acme.com",
        "subject": "Interested in your platform",
        "body": "Hi, can we schedule a call?"
    })
    assert "intent" in result
    assert "sentiment" in result
    assert "urgency" in result
    assert "entities" in result


@pytest.mark.asyncio
async def test_parse_email_extracts_name_from_email():
    result = await execute_tool("parse_email_intent", {
        "from_email": "john.smith@acme.com",
        "subject": "Demo request",
        "body": "I'd like to see a demo."
    })
    assert "name" in result["entities"]


# ─── create_crm_lead ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_crm_lead_returns_lead_id():
    result = await execute_tool("create_crm_lead", {
        "name": "John Smith",
        "email": "john@acme.com",
        "source": "inbound_email"
    })
    assert "lead_id" in result
    assert result["status"] == "created"
    assert result["lead_id"].startswith("LD-")


@pytest.mark.asyncio
async def test_create_crm_lead_ids_are_unique():
    r1 = await execute_tool("create_crm_lead", {"name": "A", "email": "a@a.com", "source": "email"})
    r2 = await execute_tool("create_crm_lead", {"name": "B", "email": "b@b.com", "source": "email"})
    assert r1["lead_id"] != r2["lead_id"]


# ─── check_calendar_availability ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_calendar_returns_slots():
    result = await execute_tool("check_calendar_availability", {
        "duration_minutes": 30
    })
    assert "available_slots" in result
    assert len(result["available_slots"]) > 0


@pytest.mark.asyncio
async def test_calendar_slots_have_datetime():
    result = await execute_tool("check_calendar_availability", {
        "duration_minutes": 30,
        "timezone": "America/New_York"
    })
    for slot in result["available_slots"]:
        assert "datetime_iso" in slot
        assert "available" in slot


# ─── schedule_meeting ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_schedule_meeting_returns_meeting_id():
    result = await execute_tool("schedule_meeting", {
        "lead_email": "john@acme.com",
        "lead_name": "John Smith",
        "datetime_iso": "2026-03-20T09:00:00Z",
        "duration_minutes": 30,
        "title": "Discovery Call"
    })
    assert "meeting_id" in result
    assert result["status"] == "scheduled"
    assert result["invite_sent"] is True


# ─── send_email ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_send_email_returns_message_id():
    result = await execute_tool("send_email", {
        "to_email": "john@acme.com",
        "to_name": "John Smith",
        "subject": "Your meeting is confirmed",
        "body_html": "<p>See you soon!</p>"
    })
    assert "message_id" in result
    assert result["status"] == "sent"
    assert result["to"] == "john@acme.com"


# ─── Unknown tool ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_unknown_tool_raises_error():
    with pytest.raises(ValueError, match="is not defined"):
        await execute_tool("nonexistent_tool", {})