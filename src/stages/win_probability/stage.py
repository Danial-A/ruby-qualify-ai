from typing import Any

from src.models import LeadData
from src.orchestration.stage_orchestrator import StageOrchestrator
from src.orchestration.strategies import WeightedAverageStrategy
from src.orchestration.aggregator import ResultAggregatorImpl
from src.schemas.results import StageResult
from src.agents.win_probability.competitive_landscape import CompetitiveLandscapeAgent
from src.agents.win_probability.stakeholder_mapping import StakeholderMappingAgent
from src.agents.win_probability.technical_compatibility import TechnicalCompatibilityAgent


class WinProbabilityStage:
    """
    Second stage: Evaluates if we can win this deal.

    Uses three specialized agents to assess:
    1. Competitive landscape and positioning
    2. Stakeholder mapping and political dynamics
    3. Technical compatibility and integration feasibility

    Decision Rule: PROCEED if average score >= 75 AND no individual score < 60

    Uses agent-core for agent lifecycle management and message passing.
    """

    STAGE_NAME = "Win Probability Assessment"

    def __init__(
        self,
        average_threshold: int = 75,
        minimum_floor: int = 60,
        weights: dict[str, float] | None = None,
    ):
        """
        Initialize the Win Probability stage.

        Args:
            average_threshold: Minimum average score required (default: 75)
            minimum_floor: Minimum individual score allowed (default: 60)
            weights: Optional weights for each agent (keyed by agent_id)
        """
        self.agent_types = [
            CompetitiveLandscapeAgent,
            StakeholderMappingAgent,
            TechnicalCompatibilityAgent,
        ]
        self.strategy = WeightedAverageStrategy(
            average_threshold=average_threshold, minimum_floor=minimum_floor, weights=weights or {}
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
        Execute the Win Probability stage.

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
