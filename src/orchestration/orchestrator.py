import asyncio
from typing import Any
from datetime import datetime

from src.models import LeadData
from src.protocols.agent import AgentProtocol, EvaluationStrategy, EvaluationStatus
from src.schemas.results import StageResult, BaseAgentResult
from src.orchestration.aggregator import ResultAggregatorImpl
from src.infrastructure.logging_config import get_logger


class StageOrchestratorImpl:
    """
    Orchestrates execution of multiple agents within a stage.
    Handles concurrent execution, result aggregation, and decision-making.
    """

    def __init__(
        self,
        stage_name: str,
        agents: list[AgentProtocol],
        strategy: EvaluationStrategy,
        aggregator: ResultAggregatorImpl | None = None,
    ):
        if len(agents) != 3:
            raise ValueError(f"Stage must have exactly 3 agents, got {len(agents)}")

        self._stage_name = stage_name
        self._agents = agents
        self._strategy = strategy
        self._aggregator = aggregator or ResultAggregatorImpl()

    @property
    def stage_name(self) -> str:
        """Name of the stage"""
        return self._stage_name

    async def execute(self, lead: LeadData, context: dict[str, Any]) -> StageResult:
        """
        Execute all agents concurrently and make a decision.

        Args:
            lead: The lead data to evaluate
            context: Execution context

        Returns:
            StageResult with decision and detailed results
        """
        # Execute all agents concurrently
        agent_results = await self._execute_agents_concurrently(lead, context)

        # Aggregate results
        aggregated = self._aggregator.aggregate(agent_results)

        # Apply decision strategy
        decision = self._strategy.evaluate(agent_results)

        # Build execution metadata
        execution_metadata = self._build_execution_metadata(agent_results)

        return StageResult(
            stage_name=self._stage_name,
            decision=decision,
            aggregated_results=aggregated,
            execution_metadata=execution_metadata,
            timestamp=datetime.utcnow(),
        )

    async def _execute_agents_concurrently(
        self, lead: LeadData, context: dict[str, Any]
    ) -> list[BaseAgentResult]:
        """
        Execute all agents concurrently using asyncio.gather.

        Args:
            lead: The lead data to evaluate
            context: Execution context

        Returns:
            List of agent results (may include errors)
        """
        # Create tasks for all agents
        tasks = [agent.evaluate(lead, context) for agent in self._agents]

        # Execute concurrently, capturing exceptions
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results, converting exceptions to error results
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                # Create error result for failed agent
                agent = self._agents[i]
                error_result = self._create_exception_result(agent, result)
                processed_results.append(error_result)
            else:
                processed_results.append(result)

        return processed_results

    def _create_exception_result(
        self, agent: AgentProtocol, exception: Exception
    ) -> BaseAgentResult:
        """Create an error result from an exception"""
        from src.schemas.results import ScoredAgentResult
        from src.protocols.agent import EvaluationStatus, DecisionOutcome

        return ScoredAgentResult(
            agent_id=agent.agent_id,
            agent_name=agent.agent_name,
            execution_time_ms=0.0,
            status=EvaluationStatus.FAILED,
            error_message=f"Unhandled exception: {str(exception)}",
            score=0,
            confidence=0.0,
            reasoning=f"Agent raised exception: {type(exception).__name__}",
            evidence={"exception_type": type(exception).__name__},
            recommendation=DecisionOutcome.REJECT,
        )

    def _build_execution_metadata(self, results: list[BaseAgentResult]) -> dict[str, Any]:
        """Build metadata about the stage execution"""
        return {
            "stage_name": self._stage_name,
            "agent_count": len(self._agents),
            "strategy_type": type(self._strategy).__name__,
            "total_execution_time_ms": sum(r.execution_time_ms for r in results),
            "successful_agents": sum(1 for r in results if r.status == EvaluationStatus.SUCCESS),
            "agent_ids": [agent.agent_id for agent in self._agents],
        }


class PipelineOrchestrator:
    """
    Orchestrates execution of multiple stages in sequence.
    Handles early termination on rejection.
    """

    def __init__(self, stages: list[StageOrchestratorImpl]):
        if len(stages) != 3:
            raise ValueError(f"Pipeline must have exactly 3 stages, got {len(stages)}")
        self._stages = stages
        self.logger = get_logger(__name__)

    async def execute(
        self, lead: LeadData, context: dict[str, Any] | None = None
    ) -> "QualificationResult":
        """
        Execute all stages sequentially until rejection or completion.

        Args:
            lead: The lead data to evaluate
            context: Optional execution context

        Returns:
            QualificationResult with final decision
        """
        self.logger.info("Starting pipeline execution for lead: %s", lead.company_name)
        self.logger.info("Pipeline has %s stages", len(self._stages))

        from src.schemas.results import QualificationResult
        from src.protocols.agent import DecisionOutcome

        context = context or {}
        stage_results = []
        start_time = datetime.utcnow()
        rejected_at_stage = None

        try:
            for i, stage in enumerate(self._stages, 1):
                self.logger.info("Executing stage %s: %s", i + 1, stage.stage_name)

                try:
                    # Execute stage
                    stage_result = await stage.execute(lead, context)
                    stage_results.append(stage_result)

                    self.logger.info(
                        "Stage %s rejected lead. Decision: %s, Confidence: %s",
                        stage_result.stage_name,
                        stage_result.decision.outcome.value,
                        stage_result.decision.confidence,
                    )

                    # Check for rejection
                    if stage_result.decision.outcome == DecisionOutcome.REJECT:
                        rejected_at_stage = stage.stage_name
                        self.logger.info(
                            f"Early termination triggered at stage: {rejected_at_stage}. "
                            f"Skipping remaining {len(self._stages) - i} stage(s)."
                        )
                        break

                except Exception as e:
                    self.logger.error(
                        f"Stage {stage.stage_name} failed with error: {str(e)}", exc_info=True
                    )
                    raise

            # Determine final decision
            self.logger.debug("Making final decision based on stage results")
            if rejected_at_stage:
                final_decision = DecisionOutcome.REJECT
                summary = self._generate_rejection_summary(rejected_at_stage, stage_results)
            else:
                # Check if last stage qualified
                last_decision = stage_results[-1].decision.outcome
                if last_decision == DecisionOutcome.QUALIFIED:
                    final_decision = DecisionOutcome.QUALIFIED
                    summary = self._generate_qualification_summary(stage_results)
                else:
                    final_decision = DecisionOutcome.REJECT
                    rejected_at_stage = stage_results[-1].stage_name
                    summary = self._generate_rejection_summary(rejected_at_stage, stage_results)

            # Calculate total execution time
            end_time = datetime.utcnow()
            total_time_ms = (end_time - start_time).total_seconds() * 1000

            self.logger.info(
                f"Pipeline execution completed. Final decision: {final_decision.value}, "
                f"Stages completed: {len(stage_results)}/{len(self._stages)}, "
                f"Total time: {total_time_ms:.2f}ms"
            )

            return QualificationResult(
                lead_id=lead.company_name,  # Use company_name as identifier
                company_name=lead.company_name,
                final_decision=final_decision,
                rejected_at_stage=rejected_at_stage,
                stage_results=stage_results,
                summary=summary,
                metadata=self._build_pipeline_metadata(stage_results),
                timestamp=end_time,
            )

        except Exception as e:
            self.logger.error(
                f"Pipeline execution failed for lead {lead.company_name}: {str(e)}", exc_info=True
            )
            raise

    def _generate_rejection_summary(
        self, rejected_stage: str, stage_results: list[StageResult]
    ) -> str:
        """Generate summary for rejected leads"""
        last_result = stage_results[-1]
        return (
            f"Lead REJECTED at {rejected_stage}.\n"
            f"Reason: {last_result.decision.reasoning}\n"
            f"Stages completed: {len(stage_results)}/3\n"
            f"Decision confidence: {last_result.decision.confidence:.2%}"
        )

    def _generate_qualification_summary(self, stage_results: list[StageResult]) -> str:
        """Generate summary for qualified leads"""
        avg_confidence = sum(s.decision.confidence for s in stage_results) / len(stage_results)
        return (
            f"Lead QUALIFIED after passing all 3 stages.\n"
            f"All evaluation criteria met successfully.\n"
            f"Average decision confidence: {avg_confidence:.2%}\n"
            f"Total evaluation time: {sum(s.total_execution_time_ms for s in stage_results):.0f}ms"
        )

    def _build_pipeline_metadata(self, stage_results: list[StageResult]) -> dict[str, Any]:
        """Build metadata about the pipeline execution"""
        return {
            "total_stages": len(self._stages),
            "stages_executed": len(stage_results),
            "total_agents_executed": sum(len(s.aggregated_results.results) for s in stage_results),
            "total_execution_time_ms": sum(s.total_execution_time_ms for s in stage_results),
            "stage_names": [s.stage_name for s in self._stages],
        }
