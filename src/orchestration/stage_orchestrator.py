"""
Stage orchestration using agent-core runtime.
Uses SingleThreadedAgentRuntime to manage agent lifecycle and message passing.
"""

import asyncio
from typing import Any, Type
from datetime import datetime
import traceback

from autogen_core import SingleThreadedAgentRuntime, AgentId

from src.models import LeadData
from src.infrastructure.messages import EvaluateLeadMessage, AgentEvaluationResponse
from src.protocols.agent import EvaluationStrategy
from src.schemas.results import StageResult, BaseAgentResult
from src.orchestration.aggregator import ResultAggregatorImpl
from src.infrastructure.logging_config import get_logger
from src.schemas.results import ScoredAgentResult
from src.protocols.agent import EvaluationStatus, DecisionOutcome
from src.schemas.results import (
    ScoredAgentResult,
    NarrativeAgentResult,
    RiskAgentResult,
    ResourceAgentResult,
)
from src.protocols.agent import EvaluationStatus


class StageOrchestrator:
    """
    Orchestrates stage execution using agent runtime.
    Manages agent registration, message passing, and result aggregation.
    """

    def __init__(
        self,
        stage_name: str,
        agent_types: list[Type],  # List of agent classes (not instances)
        strategy: EvaluationStrategy,
        aggregator: ResultAggregatorImpl | None = None,
    ):
        if len(agent_types) != 3:
            raise ValueError(f"Stage must have exactly 3 agents, got {len(agent_types)}")

        self._stage_name = stage_name
        self._agent_types = agent_types
        self._strategy = strategy
        self._aggregator = aggregator or ResultAggregatorImpl()
        self._runtime = None
        self.logger = get_logger(f"orchestrator.{stage_name.replace(' ', '_').lower()}")

    @property
    def stage_name(self) -> str:
        """Name of the stage"""
        return self._stage_name

    async def execute(self, lead: LeadData, context: dict[str, Any]) -> StageResult:
        """
        Execute all agents using agent runtime and make a decision.

        Args:
            lead: The lead data to evaluate
            context: Execution context

        Returns:
            StageResult with decision and detailed results
        """
        self.logger.info("Starting stage execution for lead: %s", lead.company_name)

        runtime = SingleThreadedAgentRuntime()

        try:
            agent_ids = []
            for agent_type in self._agent_types:
                temp_instance = agent_type()
                agent_id_str = temp_instance.agent_id_str

                self.logger.debug("Registering agent: %s", agent_id_str)
                await agent_type.register(runtime, agent_id_str, lambda at=agent_type: at())

                agent_ids.append(AgentId(type=agent_id_str, key="default"))

            self.logger.info("Registered %s agents successfully", len(agent_ids))
            runtime.start()
            self.logger.debug("agent runtime started")

            try:
                message = EvaluateLeadMessage(lead=lead, context=context)

                self.logger.info(
                    f"Sending evaluation messages to {len(agent_ids)} agents concurrently"
                )

                tasks = []
                for agent_id in agent_ids:
                    task = runtime.send_message(message, agent_id)
                    tasks.append(task)

                responses = await asyncio.gather(*tasks, return_exceptions=True)

                self.logger.debug("Received %s responses from agents", len(responses))
                agent_results = []
                for i, response in enumerate(responses):
                    if isinstance(response, Exception):
                        agent_type = self._agent_types[i]
                        self.logger.error(
                            f"Agent {agent_type.__name__} raised exception: {str(response)}",
                            exc_info=response,
                        )
                        error_result = self._create_exception_result(agent_type, response)
                        agent_results.append(error_result)
                    elif isinstance(response, AgentEvaluationResponse):
                        result = self._dict_to_result(response.result)
                        agent_results.append(result)

                        if response.success:
                            self.logger.debug(
                                "Agent %s completed successfully", response.agent_name
                            )
                        else:
                            self.logger.warning(
                                f"Agent {response.agent_name} reported failure: {response.error_message}"
                            )
                    else:
                        agent_type = self._agent_types[i]
                        self.logger.error("Unexpected response type from agent: %s", type(response))
                        error_result = self._create_exception_result(
                            agent_type, Exception(f"Unexpected response type: {type(response)}")
                        )
                        agent_results.append(error_result)

                self.logger.debug("Aggregating agent results")
                aggregated = self._aggregator.aggregate(agent_results)

                self.logger.debug("Applying decision strategy")
                decision = self._strategy.evaluate(agent_results)

                self.logger.info(
                    f"Stage decision: {decision.outcome.value}, "
                    f"Confidence: {decision.confidence:.2%}, "
                    f"Reasoning: {decision.reasoning[:100]}..."
                )

                execution_metadata = self._build_execution_metadata(agent_results)

                return StageResult(
                    stage_name=self._stage_name,
                    decision=decision,
                    aggregated_results=aggregated,
                    execution_metadata=execution_metadata,
                    timestamp=datetime.utcnow(),
                )

            except Exception as e:
                self.logger.error(
                    "Critical error during stage execution: %s", str(e), exc_info=True
                )
                self.logger.debug("Full traceback: %s", traceback.format_exc())
                raise

            finally:
                self.logger.debug("Stopping agent runtime")
                await runtime.stop()

        except Exception as e:
            self.logger.error("Failed to initialize or execute stage: %s", str(e), exc_info=True)
            raise

    def _dict_to_result(self, result_dict: dict[str, Any]) -> BaseAgentResult:
        """Convert result dictionary back to proper Pydantic model"""
        if "score" in result_dict and "recommendation" in result_dict:
            return ScoredAgentResult(**result_dict)
        elif "narrative" in result_dict:
            return NarrativeAgentResult(**result_dict)
        elif "risk_level" in result_dict:
            return RiskAgentResult(**result_dict)
        elif "resource_score" in result_dict:
            return ResourceAgentResult(**result_dict)
        else:
            raise ValueError(f"Unknown result type: {result_dict}")

    def _create_exception_result(self, agent_type: Type, exception: Exception) -> BaseAgentResult:
        """Create an error result from an exception"""
        try:
            temp_agent = agent_type()
            agent_id = temp_agent._agent_id
            agent_name = temp_agent._agent_name
        except Exception as e:
            agent_id = "unknown"
            agent_name = "Unknown Agent"
            self.logger.error("Failed to get agent id and name: %s", str(e), exc_info=True)

        return ScoredAgentResult(
            agent_id=agent_id,
            agent_name=agent_name,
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
            "agent_count": len(self._agent_types),
            "strategy_type": type(self._strategy).__name__,
            "total_execution_time_ms": sum(r.execution_time_ms for r in results),
            "successful_agents": sum(1 for r in results if r.status == EvaluationStatus.SUCCESS),
            "agent_ids": [r.agent_id for r in results],
            "runtime_type": "SingleThreadedAgentRuntime",
        }
