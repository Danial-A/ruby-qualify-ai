from typing import Any

from src.models import LeadData
from src.orchestration.orchestrator import PipelineOrchestrator
from src.schemas.results import QualificationResult
from src.stages.fit_assessment.stage import FitAssessmentStage
from src.stages.win_probability.stage import WinProbabilityStage
from src.stages.strategy_execution.stage import StrategyExecutionStage


class QualificationPipeline:
    """
    Main qualification pipeline orchestrating all three stages.

    Executes stages sequentially:
    1. Fit Assessment - Is this lead a good fit?
    2. Win Probability Assessment - Can we win this deal?
    3. Strategy & Execution Planning - Do we have a clear path to close?

    Implements early termination on rejection at any stage.
    """

    def __init__(
        self,
        fit_stage: FitAssessmentStage | None = None,
        win_stage: WinProbabilityStage | None = None,
        strategy_stage: StrategyExecutionStage | None = None,
    ):
        """
        Initialize the qualification pipeline.

        Args:
            fit_stage: Optional custom FitAssessmentStage (uses default if None)
            win_stage: Optional custom WinProbabilityStage (uses default if None)
            strategy_stage: Optional custom StrategyExecutionStage (uses default if None)
        """
        self.fit_stage = fit_stage or FitAssessmentStage()
        self.win_stage = win_stage or WinProbabilityStage()
        self.strategy_stage = strategy_stage or StrategyExecutionStage()
        self.orchestrator = PipelineOrchestrator(
            [
                self.fit_stage.orchestrator,
                self.win_stage.orchestrator,
                self.strategy_stage.orchestrator,
            ]
        )

    async def qualify(
        self, lead: LeadData | dict[str, Any], context: dict[str, Any] | None = None
    ) -> QualificationResult:
        """
        Qualify a lead through the complete pipeline.

        Args:
            lead: Lead data (LeadData model or dict)
            context: Optional execution context

        Returns:
            QualificationResult with final decision and stage-by-stage results
        """
        if isinstance(lead, dict):
            lead = LeadData(**lead)
        result = await self.orchestrator.execute(lead, context)
        return result

    @property
    def stages(self) -> list[str]:
        """Get list of stage names in the pipeline"""
        return [
            self.fit_stage.stage_name,
            self.win_stage.stage_name,
            self.strategy_stage.stage_name,
        ]


def create_default_pipeline() -> QualificationPipeline:
    """
    Factory function to create a pipeline with default configuration.

    Returns:
        QualificationPipeline with standard thresholds and settings
    """
    return QualificationPipeline()


def create_custom_pipeline(
    fit_threshold: int = 70,
    win_average_threshold: int = 75,
    win_minimum_floor: int = 60,
    resource_threshold: int = 70,
    strategy_threshold: int = 70,
) -> QualificationPipeline:
    """
    Factory function to create a pipeline with custom thresholds.

    Args:
        fit_threshold: Minimum score for fit assessment (default: 70)
        win_average_threshold: Minimum average for win probability (default: 75)
        win_minimum_floor: Minimum individual score for win probability (default: 60)
        resource_threshold: Minimum resource score (default: 70)
        strategy_threshold: Minimum strategy score (default: 70)

    Returns:
        QualificationPipeline with custom configuration
    """
    fit_stage = FitAssessmentStage(threshold=fit_threshold)
    win_stage = WinProbabilityStage(
        average_threshold=win_average_threshold, minimum_floor=win_minimum_floor
    )
    strategy_stage = StrategyExecutionStage(
        resource_threshold=resource_threshold, strategy_threshold=strategy_threshold
    )

    return QualificationPipeline(fit_stage, win_stage, strategy_stage)
