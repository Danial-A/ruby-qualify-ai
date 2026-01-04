"""
Message types for Agent communication.
These are the messages that agents will send and receive.
Using Pydantic models for type safety for nested types.
"""

from typing import Any
from pydantic import BaseModel
from src.models import LeadData


class EvaluateLeadMessage(BaseModel):
    """Message to request lead evaluation from an agent"""

    lead: LeadData
    context: dict[str, Any]


class AgentEvaluationResponse(BaseModel):
    """Response from an agent after evaluating a lead"""

    agent_id: str
    agent_name: str
    result: dict[str, Any]
    success: bool
    error_message: str | None = None
