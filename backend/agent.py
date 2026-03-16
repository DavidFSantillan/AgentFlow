""" 
WorkflowAgent - LLM agent for executing a workflow
"""
import json
import asyncio
from datetime import datetime
from typing import AsyncGenerator,Optional, Any   

import logging
from openai import AsyncOpenAI
from tools import TOOLS,execute_tool
from models import TriggerEvent

SYSTEM_PROMPT = """
You are a helpful assistant that executes a workflow based on incoming email triggers.
The workflow consists of the following steps:
1. Analyze the incoming email to extract sender info, intent, urgency, and relevant entities.
2. Create a new lead in the CRM system based on the extracted email intent and entities.
3. Schedule a meeting with the lead based on their inquiry and urgency.
4. Send a follow-up email to the lead confirming the meeting details and providing any additional information they may need."""

class WorkflowAgent:
    def __init__(self,run_id:str,redis_client=None):
        self.run_id = run_id
        self.redis_client = redis_client
        self.client=AsyncOpenAI()  
        self.messages:list[dict] = []
        self.step_taken: list[dict]= []
        self.logger = logging.getLogger(__name__)

    async def run(self,event:TriggerEvent)->  AsyncGenerator[dict,None]:
        """Main agent loop to process the trigger event and execute the workflow steps. """ 

        user_message=self._build_user_message(event)
        self.messages = [
            {"role":"system","content":SYSTEM_PROMPT},
            {"role":"user","content":user_message},
        ]

        yield self._event("start",{
            "message":"Workflow execution started",
            "run_id":self.run_id,
            "input_preview": self._preview(event.data), 
        })

        max_iterations = 10
        iteration = 0

        while iteration < max_iterations:
            iteration += 1

            yield self._event("thinking",{
                "message":f"Agent is thinking... (iteration {iteration})",
                "iteration": iteration,
            })

            response = await self.client.chat.completions.create(
                model="gpt-4o",
                messages=self.messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.1,
            )
            assistant_message = response.choices[0].message
            self.messages.append(assistant_message.model_dump(exclude_unset=True) )
            
            if response.choices[0].finish_reason == "stop":
                yield self._event("completed",{
                    "message":"Workflow execution completed successfully",
                    "run_id":self.run_id,
                    "output_preview": self._preview(self.messages[-1].get("content", "")), 
                })
                break

            if assistant_message.tool_calls:
                tool_results = []

                for tool_call in assistant_message.tool_calls:
                    tool_name = tool_call.function.name
                    tool_args=json.loads(tool_call.function.arguments)

                    yield self._event("tool_call",{
                        "tool": tool_name,
                        "args": tool_args,
                        "message": f"Agent is executing tool: {tool_name}",
                        "tool_call_id": tool_call.id,
                    })
                    try:
                        await asyncio.sleep(1)
                        result = await execute_tool(tool_name, tool_args)

                        yield self._event("tool_result",{
                            "tool": tool_name,
                            "result": result,
                            "message": f"Tool '{tool_name}' executed successfully",
                            "tool_call_id": tool_call.id,
                        })
                        tool_results.append({
                            "tool_call_id": tool_call.id,
                            "tool": tool_name,
                            "args": tool_args,
                            "result": result,
                        })

                        self.step_taken.append({
                            "tool": tool_name,
                            "args": tool_args,
                            "result": result,
                            "timestamp": datetime.utcnow().isoformat(),
                        })

                    except Exception as e:
                        error_message = str(e)
                        yield self._event("tool_error",{
                            "tool": tool_name,
                            "args": tool_args,
                            "error": error_message,
                            "message": f"Error executing tool '{tool_name}': {error_message}",
                            "tool_call_id": tool_call.id,
                        })
                        tool_results.append({
                            "tool_call_id": tool_call.id,
                            "tool": tool_name,
                            "args": tool_args,
                            "error": error_message,
                        })
                self.messages.extend(tool_results)
        yield self._event("complete",{
                "message": f"Agent completed iteration {iteration}",
                "iteration": iteration,
                "step_taken": self.step_taken[-1] if self.step_taken else None,
                "steps": self.step_taken,
                })
    def _event(self,event_type:str,data:dict[str,Any])-> dict[str,Any]:
        """Helper method to create a standardized event structure for streaming."""
        return {
            "type": event_type,
            "run_id": self.run_id,
            "timestamp": datetime.utcnow().isoformat(),
            **data,
        }
    
    def _build_user_message(self,event:TriggerEvent)-> str:
        """Construct the user message content based on the trigger event data."""
        if event.workflow_id == "email_to_crm_meeting":
            data =event.data
            return f"""Process this inbound email and execute the full workflow:
                        FROM: {data.get('from', 'unknown')}
                        SUBJECT: {data.get('subject', '')}
                        BODY:
                        {data.get('body', '')}
                        
                        Execute these steps in order:
                        1. Parse the email intent and extract lead information
                        2. Create a CRM lead with the extracted information
                        3. Check calendar availability for a 30-minute discovery call
                        4. Schedule the first available slot
                        5. Send a warm, personalized confirmation email to the lead
                        """
        else:
            return f"Process this event for workflow '{event.workflow_id}':\n{json.dumps(event.data, indent=2)}"
 
    def _preview(self, data: dict) -> str:
        if "from" in data:
            return f"Email from {data['from']}: {data.get('subject', '')}"
        return str(data)[:100]