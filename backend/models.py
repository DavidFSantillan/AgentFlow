"""
This module defines the data models used in the workflow automation system.
"""
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum
from typing import Any, Optional, List

class WorkflowStatus(str,Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class TriggerEvent(BaseModel):
    workflow_id: str = Field(...,example="email_to_crm_meeting")
    data: dict[str,Any]=Field(...,example={"from":"example@example.com",
                                            "subject":"Meeting Request",
                                            "body":"I would like to schedule a meeting to discuss our project."
                                            })

class WorkflowRun(BaseModel):
    run_id:str
    workflow_id:str
    status:WorkflowStatus
    triggered_at:datetime
    completed_at:Optional[datetime]=None
    input_data:dict[str,Any]={}
    output_data:dict[str,Any]={}
    steps_completed:list[str]=[]
    error:Optional[str]=None

class CreateWorkflowRequest(BaseModel):
    name:str
    description:str
    trigger_type:str
    steps:list[str]