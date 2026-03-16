## Architecture
ai-workflow-agent/
├── frontend/
│   └── index.html          ← Demo interactivo (sin API key requerida)
├── backend/
│   ├── main.py             ← FastAPI + WebSocket + endpoints REST
│   ├── agent.py            ← Loop de function calling con GPT-4o
│   ├── tools.py            ← 5 herramientas (email, CRM, calendar...)
│   ├── models.py           ← Schemas Pydantic
│   ├── requirements.txt
│   └── Dockerfile
├── docker-compose.yml      ← Redis + API con un comando
└── README.md               ← Documentación lista para GitHub

# AI Workflow Automation Agent

**LLM-powered agent that automates business workflows end-to-end — emails, CRM, calendars, and beyond.**

> Portfolio project demonstrating production-grade AI engineering with OpenAI function calling, LangChain, FastAPI, and Redis.

---

## What it does

Drop in a business event (like an incoming email) and the agent autonomously:

1. **Parses intent** — extracts sender, company, urgency, and interest using LLM reasoning
2. **Creates a CRM lead** — posts structured data to HubSpot / Salesforce
3. **Checks calendar availability** — queries Google Calendar or Calendly
4. **Schedules a meeting** — creates the event and generates a Zoom link
5. **Sends a confirmation** — delivers a personalized email via SendGrid

All steps stream in real-time to your UI via WebSocket.

---

## Architecture

```
                  ┌─────────────────────────────────────────┐
                  │            FastAPI Backend               │
                  │                                          │
Trigger Event ──▶ │  POST /trigger                           │
                  │       │                                  │
                  │       ▼                                  │
                  │  WorkflowAgent ◀── SYSTEM PROMPT         │
                  │       │                                  │
                  │       ├── GPT-4o (function calling) ◀──▶ Tools
                  │       │      ├── parse_email_intent      │
                  │       │      ├── create_crm_lead         │
                  │       │      ├── check_calendar          │
                  │       │      ├── schedule_meeting        │
                  │       │      └── send_email              │
                  │       │                                  │
                  │       ▼                                  │
                  │  Redis Pub/Sub ──▶ WebSocket ──▶ UI      │
                  └─────────────────────────────────────────┘
```

## Key Technical Decisions

| Decision | Rationale |
|---|---|
| **OpenAI function calling over prompt engineering** | Structured, reliable tool invocation — no regex parsing needed |
| **Streaming via WebSocket** | Real-time UX; agents can take 5–30s, polling would be poor DX |
| **Redis Pub/Sub for events** | Decouples execution from delivery; supports multi-instance deploys |
| **Async generator pattern** | Agent yields events as it runs — natural fit for streaming |
| **Tool layer abstraction** | Swap HubSpot for Salesforce by changing one function, nothing else |

---

## Stack

- **LLM** — OpenAI GPT-4o with function calling (or Claude claude-sonnet-4-20250514 via Anthropic API)
- **Agent framework** — LangChain agents + custom function calling loop
- **Backend** — FastAPI + Uvicorn (async)
- **State / messaging** — Redis (Pub/Sub + key-value run state)
- **Real-time** — WebSocket (native FastAPI)
- **Integrations** — HubSpot CRM, Google Calendar, SendGrid, Zoom (simulated, easy to swap real keys)

---

## Getting Started

### Prerequisites

- Python 3.11+
- Redis running locally (`redis-server`)
- OpenAI API key

### Install & Run

```bash
cd backend
pip install -r requirements.txt

# Set your API key
export OPENAI_API_KEY=sk-...

# Start the server
uvicorn main:app --reload --port 8000
```

Open `frontend/index.html` in your browser for the interactive demo.

### API Reference

```bash
# Trigger a workflow
curl -X POST http://localhost:8000/trigger \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_id": "email_to_crm_meeting",
    "data": {
      "from": "john@acme.com",
      "subject": "Interested in your platform",
      "body": "Hi, can we schedule a call this week?"
    }
  }'

# Connect to real-time log stream
# ws://localhost:8000/ws/{run_id}

# Get run state
curl http://localhost:8000/runs/{run_id}
```

---

## Adding New Workflows

1. Define your tools in `tools.py` (add to `TOOLS` list + `execute_tool` handler)
2. Add a new workflow template in `main.py` → `list_workflows()`
3. Add a case in `agent.py` → `_build_user_message()` with the prompt for your workflow

The agent handles the reasoning — you just define the available tools and the goal.

---

## Extending to Production

- **Authentication**: Add JWT middleware to `/trigger` and `/ws` endpoints
- **Real integrations**: Replace simulated tool handlers in `tools.py` with real API clients
- **Rate limiting**: Add Redis-based rate limiting per API key
- **Observability**: Emit spans to LangSmith / Langfuse for agent tracing
- **Retry logic**: Wrap tool calls in exponential backoff for flaky external APIs
- **Zapier/Make**: Expose a webhook endpoint that Zapier can call as a trigger

---

## Why this is worth hiring for

This project demonstrates:
- Understanding of LLM agent patterns (ReAct loop, function calling vs. chain-of-thought)
- Production backend design (async FastAPI, WebSocket streaming, Redis)
- API integration architecture (clean tool abstraction layer)
- Real business problem-solving (automating SDR workflows)

---

*Built by [Your Name] · [your@email.com] · [linkedin/yourprofile]*