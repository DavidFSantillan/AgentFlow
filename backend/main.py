"""
AI WorkFlow Automation System
"""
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
app = FastAPI(
    title="AI Workflow Automation System",
    description="A system to automate workflows using AI agents.",
    version="1.0.0",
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

@app.on_event("startup")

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
        await redis_client.publish(f"run:{run_id}:events", json.dumps(message))
        logging.info(f"Published message to Redis channel run:{run_id}:events")

async def run_agent(agent: WorkflowAgent, event:TriggerEvent, run_id: str):
    try:
        async for step_event in agent.run(event):
            await broadcast(run_id, step_event)
        await broadcast(run_id, {"type": "workflow_completed",
                                "run_id": run_id,
                                "timestamp": datetime.utcnow().isoformat()})
    except Exception as e:
        logging.error(f"Error running agent: {e}")
        await broadcast(run_id, {"type": "workflow_error",
                                 "run_id": run_id,
                                 "timestamp": datetime.utcnow().isoformat(), 
                                 "error": str(e)})