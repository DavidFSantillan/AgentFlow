""" 
Test for FastAPI endpoints
"""
from unittest.mock import AsyncMock, patch
import sys
import os

import pytest

sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app


# --Health
@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "timestamp" in response.json()

# ---Workflows
@pytest.mark.asyncio
async def test_list_workflows(client):
    response = await client.get("/workflows")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0

@pytest.mark.asyncio
async def test_workflow_has_required_fields(client):
    response =await client.get("/workflows")
    workflows = response.json()

    for wf in workflows:
        assert "id" in wf
        assert "name" in wf
        assert "description" in wf
        assert "steps" in wf

# ---Trigger
@pytest.mark.asyncio
async def test_trigger_valid_workflow(client):
    payload = {
        "workflow_id": "email_to_crm_meeting",
        "data": {
            "from": "test@example.com",
            "subject": "Interested in your product",
            "body": "I would like to learn more about your platform."
        }
    }

    with patch("main.asyncio.create_task"):
        response = await client.post("/trigger", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert "run_id" in data
    assert data["status"] == "started"
    assert "message" in data

@pytest.mark.asyncio
async def test_trigger_missing_workflow_id(client):
    payload = {
        "data": {
            "from": "test@example.com"}}
    response = await client.post("/trigger", json=payload)
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_trigger_missing_workflow_data(client):
    payload = {"workflow_id": "email_to_crm_meeting" }
    response = await client.post("/trigger", json=payload)
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_trigger_returns_unique_runs_ind(client):
    payload = {
        "workflow_id": "email_to_crm_meeting",
        "data": {
            "from": "test@example.com",
            "subject": "Interested in your product",
            "body": "I would like to learn more about your platform."
        }
    }

    with patch("main.asyncio.create_task"):
        r1 = await client.post("/trigger", json=payload)
        r2 = await client.post("/trigger", json=payload)
 
    assert r1.json()["run_id"] != r2.json()["run_id"]

# ---Runs
@pytest.mark.asyncio
async def test_get_run_not_found(client):
    response = await client.get("/runs/nonexistent")
    assert response.status_code == 404
    
@pytest.mark.asyncio
async def test_get_run_with_redis(client):
    mock_run_data ='{"run_id":"test_123","status":"completed"}'
    with patch("main.redis_client") as mock_redis:
        mock_redis.get = AsyncMock(return_value=mock_run_data)
        response = await client.get("/runs/test_123")
    assert response.status_code == 200
    assert response.json()["run_id"] == "test_123"
    assert response.json()["status"] == "completed"