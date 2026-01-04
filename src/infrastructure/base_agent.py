"""
Base agent classes using agent-core framework.
All agents should inherit from these base classes.
"""

from abc import abstractmethod
from typing import Any
import time
from datetime import datetime
import traceback

from autogen_core import RoutedAgent, MessageContext, message_handler

from src.models import LeadData
from src.infrastructure.messages import EvaluateLeadMessage, AgentEvaluationResponse
from src.protocols.agent import EvaluationStatus
from src.schemas.results import (
    ScoredAgentResult,
    NarrativeAgentResult,
    RiskAgentResult,
    ResourceAgentResult,
)
from src.infrastructure.logging_config import get_logger


class ScoringAgent(RoutedAgent):
    """
    Base class for scoring agents using agent framework.
    Agents that produce numeric scores should inherit from this.
    """

    def __init__(self, agent_id: str, agent_name: str):
        super().__init__(description=agent_name)
        self.agent_id_str = agent_id
        self.agent_name_str = agent_name
        self.logger = get_logger(f"agents.{agent_id}")

    @message_handler
    async def handle_evaluate_lead(
        self, message: EvaluateLeadMessage, ctx: MessageContext
    ) -> AgentEvaluationResponse:
        """Handle lead evaluation request"""
        self.logger.info("Starting evaluation for lead: %s", message.lead.company_name)
        start_time = time.perf_counter()

        try:
            result = await self._evaluate_impl(message.lead, message.context)

            # Set timing
            execution_time = (time.perf_counter() - start_time) * 1000
            result.execution_time_ms = execution_time
            result.timestamp = datetime.utcnow()

            self.logger.info(
                f"Evaluation completed successfully. Score: {result.score}/100, "
                f"Confidence: {result.confidence:.2%}, Time: {execution_time:.2f}ms"
            )

            # Convert to dict for response
            result_dict = result.model_dump()

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=result_dict,
                success=True,
            )

        except Exception as e:
            execution_time = (time.perf_counter() - start_time) * 1000

            self.logger.error(
                f"Evaluation failed for lead {message.lead.company_name}: {str(e)}", exc_info=True
            )
            self.logger.debug("Full traceback: %s", traceback.format_exc())

            error_result = self._create_error_result(str(e), execution_time)

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=error_result.model_dump(),
                success=False,
                error_message=str(e),
            )

    @abstractmethod
    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ScoredAgentResult:
        """Implementation-specific evaluation logic"""
        pass

    def _create_error_result(
        self, error_message: str, execution_time_ms: float
    ) -> ScoredAgentResult:
        """Create error result for scoring agents"""
        from src.protocols.agent import DecisionOutcome

        return ScoredAgentResult(
            agent_id=self.agent_id_str,
            agent_name=self.agent_name_str,
            execution_time_ms=execution_time_ms,
            status=EvaluationStatus.FAILED,
            error_message=error_message,
            score=0,
            confidence=0.0,
            reasoning=f"Agent failed: {error_message}",
            evidence={"error": error_message},
            recommendation=DecisionOutcome.REJECT,
        )


class NarrativeAgent(RoutedAgent):
    """
    Base class for narrative agents using agent framework.
    Agents that produce narrative analysis should inherit from this.
    """

    def __init__(self, agent_id: str, agent_name: str):
        super().__init__(description=agent_name)
        self.agent_id_str = agent_id
        self.agent_name_str = agent_name
        self.logger = get_logger(f"agents.{agent_id}")

    @message_handler
    async def handle_evaluate_lead(
        self, message: EvaluateLeadMessage, ctx: MessageContext
    ) -> AgentEvaluationResponse:
        """Handle lead evaluation request"""
        start_time = time.perf_counter()

        self.logger.info("Starting narrative analysis for lead: %s", message.lead.company_name)

        try:
            result = await self._evaluate_impl(message.lead, message.context)

            execution_time = (time.perf_counter() - start_time) * 1000
            result.execution_time_ms = execution_time
            result.timestamp = datetime.utcnow()

            self.logger.info(
                f"Narrative analysis completed. Narrative length: {len(result.narrative)} chars, "
                f"Confidence: {result.confidence:.2%}, Time: {execution_time:.2f}ms"
            )

            result_dict = result.model_dump()

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=result_dict,
                success=True,
            )

        except Exception as e:
            execution_time = (time.perf_counter() - start_time) * 1000

            self.logger.error(
                f"Narrative analysis failed for lead {message.lead.company_name}: {str(e)}",
                exc_info=True,
            )

            error_result = self._create_error_result(str(e), execution_time)

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=error_result.model_dump(),
                success=False,
                error_message=str(e),
            )

    @abstractmethod
    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> NarrativeAgentResult:
        """Implementation-specific evaluation logic"""
        pass

    def _create_error_result(
        self, error_message: str, execution_time_ms: float
    ) -> NarrativeAgentResult:
        """Create error result for narrative agents"""
        return NarrativeAgentResult(
            agent_id=self.agent_id_str,
            agent_name=self.agent_name_str,
            execution_time_ms=execution_time_ms,
            status=EvaluationStatus.FAILED,
            error_message=error_message,
            narrative=f"Agent failed: {error_message}",
            extracted_metrics={},
            key_findings=[],
            confidence=0.0,
        )


class RiskAgent(RoutedAgent):
    """Base class for risk assessment agents using agent framework"""

    def __init__(self, agent_id: str, agent_name: str):
        super().__init__(description=agent_name)
        self.agent_id_str = agent_id
        self.agent_name_str = agent_name
        self.logger = get_logger(f"agents.{agent_id}")

    @message_handler
    async def handle_evaluate_lead(
        self, message: EvaluateLeadMessage, ctx: MessageContext
    ) -> AgentEvaluationResponse:
        """Handle lead evaluation request"""
        start_time = time.perf_counter()

        try:
            result = await self._evaluate_impl(message.lead, message.context)

            execution_time = (time.perf_counter() - start_time) * 1000
            result.execution_time_ms = execution_time
            result.timestamp = datetime.utcnow()

            result_dict = result.model_dump()

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=result_dict,
                success=True,
            )

        except Exception as e:
            execution_time = (time.perf_counter() - start_time) * 1000
            error_result = self._create_error_result(str(e), execution_time)

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=error_result.model_dump(),
                success=False,
                error_message=str(e),
            )

    @abstractmethod
    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> RiskAgentResult:
        """Implementation-specific evaluation logic"""
        pass

    def _create_error_result(self, error_message: str, execution_time_ms: float) -> RiskAgentResult:
        """Create error result for risk agents"""
        from src.protocols.agent import RiskLevel

        return RiskAgentResult(
            agent_id=self.agent_id_str,
            agent_name=self.agent_name_str,
            execution_time_ms=execution_time_ms,
            status=EvaluationStatus.FAILED,
            error_message=error_message,
            risk_level=RiskLevel.HIGH,
            risk_factors=[{"type": "error", "description": error_message}],
            risk_score=100,
            mitigation_strategies=[],
            reasoning=f"Risk assessment failed: {error_message}",
        )


class ResourceAgent(RoutedAgent):
    """Base class for resource assessment agents using agent framework"""

    def __init__(self, agent_id: str, agent_name: str):
        super().__init__(description=agent_name)
        self.agent_id_str = agent_id
        self.agent_name_str = agent_name
        self.logger = get_logger(f"agents.{agent_id}")

    @message_handler
    async def handle_evaluate_lead(
        self, message: EvaluateLeadMessage, ctx: MessageContext
    ) -> AgentEvaluationResponse:
        """Handle lead evaluation request"""
        start_time = time.perf_counter()

        try:
            result = await self._evaluate_impl(message.lead, message.context)

            execution_time = (time.perf_counter() - start_time) * 1000
            result.execution_time_ms = execution_time
            result.timestamp = datetime.utcnow()

            result_dict = result.model_dump()

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=result_dict,
                success=True,
            )

        except Exception as e:
            execution_time = (time.perf_counter() - start_time) * 1000
            error_result = self._create_error_result(str(e), execution_time)

            return AgentEvaluationResponse(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                result=error_result.model_dump(),
                success=False,
                error_message=str(e),
            )

    @abstractmethod
    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ResourceAgentResult:
        """Implementation-specific evaluation logic"""
        pass

    def _create_error_result(
        self, error_message: str, execution_time_ms: float
    ) -> ResourceAgentResult:
        """Create error result for resource agents"""
        return ResourceAgentResult(
            agent_id=self.agent_id_str,
            agent_name=self.agent_name_str,
            execution_time_ms=execution_time_ms,
            status=EvaluationStatus.FAILED,
            error_message=error_message,
            resource_score=0,
            required_resources=[],
            capacity_assessment="Unable to assess due to error",
            reasoning=f"Resource assessment failed: {error_message}",
        )
