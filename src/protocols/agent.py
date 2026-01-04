from typing import Protocol, Any, runtime_checkable
from datetime import datetime
from enum import Enum

from src.models import LeadData


class EvaluationStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"
    SKIPPED = "skipped"


class DecisionOutcome(str, Enum):
    PROCEED = "proceed"
    REJECT = "reject"
    QUALIFIED = "qualified"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@runtime_checkable
class AgentEvaluation(Protocol):
    """Base protocol for all agent evaluation results"""

    agent_id: str
    agent_name: str
    timestamp: datetime
    execution_time_ms: float
    status: EvaluationStatus


@runtime_checkable
class AgentProtocol(Protocol):
    """Protocol that all agents must implement"""

    @property
    def agent_id(self) -> str:
        """Unique identifier for the agent"""
        ...

    @property
    def agent_name(self) -> str:
        """Human-readable name for the agent"""
        ...

    async def evaluate(self, lead: LeadData, context: dict[str, Any]) -> AgentEvaluation:
        """
        Evaluate a lead and return structured results.

        Args:
            lead: The lead data to evaluate
            context: Additional context for evaluation

        Returns:
            AgentEvaluation result with agent-specific data
        """
        ...


@runtime_checkable
class EvaluationStrategy(Protocol):
    """Protocol for stage decision strategies"""

    def evaluate(self, results: list[AgentEvaluation]) -> "StageDecision":
        """
        Apply decision logic to aggregated agent results.

        Args:
            results: List of agent evaluation results

        Returns:
            StageDecision with outcome and reasoning
        """
        ...


@runtime_checkable
class ResultAggregator(Protocol):
    """Protocol for result aggregation"""

    def aggregate(self, results: list[AgentEvaluation]) -> "AggregatedResult":
        """
        Aggregate and validate agent results.

        Args:
            results: List of agent evaluation results

        Returns:
            AggregatedResult with validated and enriched data
        """
        ...


@runtime_checkable
class StageOrchestrator(Protocol):
    """Protocol for stage execution orchestration"""

    @property
    def stage_name(self) -> str:
        """Name of the stage"""
        ...

    async def execute(self, lead: LeadData, context: dict[str, Any]) -> "StageResult":
        """
        Execute the stage with all its agents.

        Args:
            lead: The lead data to evaluate
            context: Execution context

        Returns:
            StageResult with decision and detailed results
        """
        ...
