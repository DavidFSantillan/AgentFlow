"""
AI WorkFlow Automation System
"""
import os
from dotenv import load_dotenv
from email.mime import message
from fastapi import (FastAPI, 
                     WebSocket, 
                     WebSocketDisconnect, 
                     HTTPException
                    )
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import asyncio
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional
import redis.asyncio as redis
from agent import WorkflowAgent
from models import (WorkflowStatus, 
                    TriggerEvent,
                    WorkflowStatus,
                    WorkflowRun,
                    CreateWorkflowRequest,
                    )
import logging
from contextlib import asynccontextmanager

load_dotenv() 
# Lifespan function to manage Redis connection setup and teardown
@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    try:
        redis_client = redis.from_url(os.getenv("REDIS_URL"), decode_responses=True)
        await redis_client.ping()
        logging.info("Connected to Redis successfully")
    except Exception as e:
        logging.error(f"Failed to connect to Redis: {e}")
        redis_client = None
    yield
    if redis_client:
        await redis_client.close()
        logging.info("Redis connection closed")

# App instance
app = FastAPI(
    title="AI Workflow Automation System",
    description="A system to automate workflows using AI agents.",
    version="1.0.0",
    lifespan=lifespan
)

log=logging.getLogger("uvicorn").setLevel(logging.INFO)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

redis_client: Optional[redis.Redis] = None
activate_connections: dict[str, list[WebSocket]] = {}

async def startup():
    global redis_client
    try:
        redis_client = redis.from_url(os.getenv("REDIS_URL"), decode_responses=True)
        await redis_client.ping()
        logging.info("Connected to Redis successfully")
    except Exception as e:
        logging.error(f"Failed to connect to Redis: {e}")
        redis_client = None

async def shutdown():
    if redis_client:
        await redis_client.close()
        logging.info("Redis connection closed")

# ---Rset endpoints
@app.get("/health")
async def health():
    return {"status":"ok","timestamp":datetime.now().isoformat()}
@app.get("/workflows",tags=["Workflows"])
async def list_workflows():
    # Return all available workflows templates

    workflows =[
            {
                "id": "email_to_crm_meeting",
                "name": "Email → CRM Lead → Meeting",
                "description": "When an interested client emails, create a CRM lead and schedule a discovery call.",
                "trigger": "incoming_email",
                "steps": ["parse_email", "create_crm_lead", "schedule_meeting", "send_confirmation"],
            },
            {
                "id": "support_ticket_escalation",
                "name": "Support Ticket Escalation",
                "description": "Classify incoming support emails and route urgent ones to Slack + create Jira ticket.",
                "trigger": "incoming_email",
                "steps": ["classify_email", "create_ticket", "notify_slack"],
            },
            {
                "id": "lead_nurture_sequence",
                "name": "Lead Nurture Sequence",
                "description": "Score new CRM leads and enroll them in the right email sequence.",
                "trigger": "new_crm_lead",
                "steps": ["score_lead", "segment_lead", "enroll_sequence"],
            },
        ]
    return workflows

@app.post("/trigger",tags=["Execution"])
async def trigger_workflow(event: TriggerEvent):
    run_id = str(uuid.uuid4())
    agent = WorkflowAgent(run_id=run_id, redis_client=redis_client)
                          
    run=WorkflowRun(
        run_id=run_id,
        workflow_id=event.workflow_id,
        status=WorkflowStatus.IN_PROGRESS,
        triggered_at=datetime.utcnow(),
        input_data=event.data, 
                          )
    
    if redis_client:
        await redis_client.set(f"run:{run_id}",run.model_dump_json(), ex=3600)

    asyncio.create_task(
        run_agent_and_broadscast(agent,event,run_id)
    )
    return {"run_id":run_id,"status":"started","message":"Agent is processing the request"}

@app.get("/runs/{run_id}",tags=["Execution"])
async def get_run(run_id:str):
    if redis_client:
        data = await redis_client.get(f"run:{run_id}")
        if data:
            return json.loads(data)
    raise HTTPException(status_code=404, detail="Run not found")

# ---WebSocket

@app.websocket("/ws/{run_id}")
async def websocket_endpoint(websocket: WebSocket, run_id:str):
    await websocket.accept()
    if run_id not in activate_connections:
        activate_connections[run_id] = []
    activate_connections[run_id].append(websocket)
    try:
        while True:
            await websocket.receive_text() 
    except WebSocketDisconnect:
        activate_connections[run_id].remove(websocket)

# ---Internal helpers

async def broadcast(run_id:str,message:dict):
    if run_id in activate_connections:
        dead=[]
        for ws in activate_connections[run_id]:
            try:
                await ws.send_json(message)
            except Exception as e:
                logging.error(f"Error sending message to WebSocket: {e}")
                dead.append(ws)
        for ws in dead:
            activate_connections[run_id].remove(ws)
    if redis_client:
        await redis_client.publish(f"run:{run_id}:events",json.dumps(message))
    
async def run_agent_and_broadscast(agent:WorkflowAgent,event:TriggerEvent,run_id:str):
    try:
        async for step_event in agent.run(event):
            await broadcast(run_id,step_event)
        await broadcast(run_id,{"type":"done","run_id":run_id})
    except Exception as e:
        logging.error(f"Error running agent: {e}")
        await broadcast(run_id,{"type":"error","run_id":run_id,"error":str(e)})