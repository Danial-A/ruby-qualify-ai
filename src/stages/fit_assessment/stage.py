from typing import Any

from src.models import LeadData
from src.orchestration.stage_orchestrator import StageOrchestrator
from src.orchestration.strategies import UnanimousApprovalStrategy
from src.orchestration.aggregator import ResultAggregatorImpl
from src.schemas.results import StageResult
from src.agents.fit_assessment.ideal_customer_profile import IdealCustomerProfileAgent
from src.agents.fit_assessment.budget_capacity import BudgetCapacityAgent
from src.agents.fit_assessment.market_intelligence import MarketIntelligenceAgent


class FitAssessmentStage:
    """
    First stage: Evaluates if the lead is a good fit for the product.

    Uses three specialized agents to assess:
    1. Ideal Customer Profile alignment
    2. Budget capacity and financial viability
    3. Market intelligence and positioning

    Decision Rule: PROCEED if ALL three agents score >= 70, otherwise REJECT

    Uses agent-core for agent lifecycle management and message passing.
    """

    STAGE_NAME = "Fit Assessment"

    def __init__(self, threshold: int = 70):
        """
        Initialize the Fit Assessment stage.

        Args:
            threshold: Minimum score required from each agent (default: 70)
        """
        self.agent_types = [IdealCustomerProfileAgent, BudgetCapacityAgent, MarketIntelligenceAgent]
        self.strategy = UnanimousApprovalStrategy(threshold=threshold)
        self.aggregator = ResultAggregatorImpl()
        self.orchestrator = StageOrchestrator(
            stage_name=self.STAGE_NAME,
            agent_types=self.agent_types,
            strategy=self.strategy,
            aggregator=self.aggregator,
        )

    async def execute(self, lead: LeadData, context: dict[str, Any] | None = None) -> StageResult:
        """
        Execute the Fit Assessment stage.

        Args:
            lead: The lead to evaluate
            context: Optional execution context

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
