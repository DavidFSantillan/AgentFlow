"""
Tools definitions for the backend.
Each tool map to a real API call, and the tool execution will be handled by the backend.
"""
import json
import random
import string
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
import logging
# ------OpenAI Function Calling Schema------

TOOLS = [
    {
        "type": "function",
        "function":{
            "name":"parse_email_intent",
            "description":"Analyze an incoming email to extract sender info, inten, urgency, and relevant entities",
            "parameters":{
                "type":"object",
                "properties":{
                    "from_email":{"type":"string","description":"Sender email dress"},
                    "subject":{"type":"string","description":"Email subject line"},
                    "body":{"type":"string","description":"Email body content"},
                },
                "required":["from_email","subject","body"],
            },
        },
    },
    {
        "type": "function",
        "function":{
            "name":"create_crm_lead",
            "description":"Create a new lead in the CRM system based on extracted email intent and entities",
            "parameters":{
                "type":"object",
                "properties":{
                    "name":{"type":"string","description":"Lead name, typically extracted from email content"},
                    "email":{"type":"string","description":"Lead email address, typically extracted from email content"},
                    "company":{"type":"string","description":"Lead company name, if available"},
                    "source":{"type":"string","description":"Source of the lead, e.g., 'email'"},
                    "interest":{"type":"string","description":"Brief description of the lead's interest or inquiry"},
                    "urgency":{"type":"string","description":"Urgency level of the lead's inquiry, e.g., 'high', 'medium', 'low'"},
                    "notes":{"type":"string","description":"Additional notes or context about the lead, if available"},
                },
                "required":["name","email","source"],
            },
        },
    },
    {
        "type": "function",
        "function":{
            "name":"schedule_meeting",
            "description":"Schedule a meeting with the lead based on their inquiry and urgency",
            "parameters":{
                "type":"object",
                "properties":{
                    "duration_minutes":{"type":"integer","description":"Duration of the meeting in minutes"},
                    "timezone":{"type":"string","description":"Timezone of the lead, if known, to help propose meeting times"},
                    "prefered_times":{"type":"array","items":{"type":"string"},"description":"List of preferred meeting times proposed to the lead, if available"},
                    "urgency":{"type":"string","description":"Urgency level of the lead's inquiry, e.g., 'high', 'medium', 'low', to help prioritize scheduling"},
                    "lead_email":{"type":"string","description":"Lead email address to send the meeting invitation to"},
                },
                "required":["lead_email","urgency","duration_minutes"],
            },
        },
    },
    {
        "type": "function",
        "function":{
            "name":"send_email",
            "description":"Send an email response to the lead based on their inquiry and the actions taken (e.g., lead creation, meeting scheduling)",
            "parameters":{
                "type":"object",
                "properties":{
                    "to_email":{"type":"string","description":"Recipient email address, typically the lead's email"},
                    "name":{"type":"string","description":"Recipient name, if available, to personalize the email greeting"},
                    "subject":{"type":"string","description":"Subject line for the response email"},
                    "body":{"type":"string","description":"Body content of the response email, which may include information about the lead creation, meeting details, or next steps"},
                    "reply_to_email":{"type":"string","description":"Email address for the lead to reply to, if different from the sender's email"},
                },
                "required":["to_email","name","subject","body"],
            },
        },
    }
]

# ------Tool Execution Logic------
async def execute_tool(tool_name: str, args:dict[str,Any])-> dict[str,Any]:
    """
    Execute a tool based on its name and provided arguments.
    """
    handlers = {
        "parse_email_intent":_parse_email_intent,
        "create_crm_lead": _create_crm_lead,
        "check_calendar_availability": _check_calendar_availability,
        "schedule_meeting": _schedule_meeting,
        "send_email": _send_email,
    }
    handler = handlers.get(tool_name)
    if not handler:
        raise ValueError(f"Tool '{tool_name}' is not defined.")
    return await handler(**args)

async def _parse_email_intent(from_email:str, subject:str, body:str)-> dict[str,Any]:
    """
    Mock implementation of parsing email intent.
    In a real implementation, this would involve NLP techniques to extract meaningful information from the email content.
    """
    # For demonstration, we will return hardcoded values based on simple keyword checks
    return {
        "intent": "sales_inquiry",
        "sentiment": "positive",
        "urgency": "medium",
        "entities": {
            "name": from_email.split("@")[0].replace(".", " ").title(),
            "company": from_email.split("@")[1].split(".")[0].title(),
            "product_interest": "platform_demo",
        },
        "summary": f"Inbound inquiry from {from_email} expressing interest after seeing the product.",
    }

async def _create_crm_lead(name: str, email: str, source: str,
                            company: str = "", interest: str = "",
                            urgency: str = "medium", notes: str = "") -> dict:
    """Simulates HubSpot/Salesforce lead creation."""
    lead_id = "LD-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    return {
        "lead_id": lead_id,
        "status": "created",
        "crm_url": f"https://app.hubspot.com/contacts/{lead_id}",
        "pipeline_stage": "New Lead",
        "assigned_to": "Sales Team",
    }

async def _check_calendar_availability(duration_minutes: int,
                                        timezone: str = "UTC",
                                        preferred_times: list = []) -> dict:
    """Simulates Google Calendar / Calendly availability check."""
    slots = []
    base = datetime.utcnow()
    for day_offset in [1, 2, 3]:
        for hour in [9, 14, 16]:
            slot_time = base + timedelta(days=day_offset)
            slot_time = slot_time.replace(hour=hour, minute=0, second=0, microsecond=0)
            slots.append({
                "datetime_iso": slot_time.isoformat() + "Z",
                "datetime_human": slot_time.strftime("%A, %B %d at %I:%M %p UTC"),
                "available": True,
            })
    return {
        "available_slots": slots[:4],
        "timezone": timezone,
        "duration_minutes": duration_minutes,
    }

async def _schedule_meeting(lead_email: str, lead_name: str, datetime_iso: str,
                             duration_minutes: int, title: str,
                             description: str = "", meeting_link: str = "") -> dict:
    """Simulates Google Calendar event creation + Zoom link generation."""
    meeting_id = "MTG-" + "".join(random.choices(string.digits, k=10))
    return {
        "meeting_id": meeting_id,
        "status": "scheduled",
        "calendar_event_url": f"https://calendar.google.com/event/{meeting_id}",
        "meeting_link": meeting_link or f"https://zoom.us/j/{meeting_id}",
        "invite_sent": True,
        "datetime_iso": datetime_iso,
    }

async def _send_email(to_email: str, to_name: str, subject: str,
                      body_html: str, reply_to: str = "") -> dict:
    """Simulates sending an email via SendGrid/Mailgun."""
    message_id = "msg_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=16))
    return {
        "message_id": message_id,
        "status": "sent",
        "to": to_email,
        "subject": subject,
        "delivered_at": datetime.utcnow().isoformat() + "Z",
    }