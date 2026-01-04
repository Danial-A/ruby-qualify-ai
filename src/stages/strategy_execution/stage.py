from typing import Any

from src.models import LeadData
from src.orchestration.stage_orchestrator import StageOrchestrator
from src.orchestration.strategies import MultiCriteriaStrategy
from src.orchestration.aggregator import ResultAggregatorImpl
from src.schemas.results import StageResult
from src.protocols.agent import RiskLevel
from src.agents.strategy_execution.risk_assessment import RiskAssessmentAgent
from src.agents.strategy_execution.resource_allocation import ResourceAllocationAgent
from src.agents.strategy_execution.closing_strategy import ClosingStrategyAgent


class StrategyExecutionStage:
    """
    Third stage: Evaluates if we have a clear path to close.

    Uses three specialized agents to assess:
    1. Risk assessment and mitigation strategies
    2. Resource allocation and capacity planning
    3. Closing strategy and execution playbook

    Decision Rule: QUALIFIED if risk_level <= MEDIUM AND
                   resource_score >= 70 AND strategy_score >= 70

    Uses agent-core for agent lifecycle management and message passing.
    """

    STAGE_NAME = "Strategy & Execution Planning"

    def __init__(
        self,
        risk_threshold: RiskLevel = RiskLevel.MEDIUM,
        resource_threshold: int = 70,
        strategy_threshold: int = 70,
    ):
        """
        Initialize the Strategy Execution stage.

        Args:
            risk_threshold: Maximum acceptable risk level (default: MEDIUM)
            resource_threshold: Minimum resource score required (default: 70)
            strategy_threshold: Minimum strategy score required (default: 70)
        """
        self.agent_types = [RiskAssessmentAgent, ResourceAllocationAgent, ClosingStrategyAgent]
        self.strategy = MultiCriteriaStrategy(
            risk_threshold=risk_threshold,
            resource_threshold=resource_threshold,
            strategy_threshold=strategy_threshold,
        )
        self.aggregator = ResultAggregatorImpl()
        self.orchestrator = StageOrchestrator(
            stage_name=self.STAGE_NAME,
            agent_types=self.agent_types,
            strategy=self.strategy,
            aggregator=self.aggregator,
        )

    async def execute(self, lead: LeadData, context: dict[str, Any] | None = None) -> StageResult:
        """
        Execute the Strategy Execution stage.

        Args:
            lead: The lead to evaluate
            context: Optional execution context (can include previous stage results)

        Returns:
            StageResult with decision and detailed agent results
        """
        context = context or {}
        context["stage"] = self.STAGE_NAME

        return await self.orchestrator.execute(lead, context)

    @property
    def stage_name(self) -> str:
        """Name of the stage"""
        return self.STAGE_NAME
