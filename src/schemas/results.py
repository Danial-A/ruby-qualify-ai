from typing import Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, computed_field

from src.protocols.agent import EvaluationStatus, DecisionOutcome, RiskLevel


class BaseAgentResult(BaseModel):
    """Base class for all agent results"""

    agent_id: str
    agent_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    execution_time_ms: float
    status: EvaluationStatus
    error_message: Optional[str] = None

    class Config:
        frozen = False


class ScoredAgentResult(BaseAgentResult):
    """Result for agents that produce numeric scores"""

    score: int = Field(ge=0, le=100, description="Score from 0-100")
    confidence: float = Field(ge=0.0, le=1.0, default=1.0, description="Confidence in the score")
    reasoning: str = Field(description="Explanation of the score")
    evidence: dict[str, Any] = Field(default_factory=dict, description="Supporting evidence")
    recommendation: DecisionOutcome

    @computed_field
    @property
    def weighted_score(self) -> float:
        """Score adjusted by confidence"""
        return self.score * self.confidence


class NarrativeAgentResult(BaseAgentResult):
    """Result for agents that produce narrative analysis"""

    narrative: str = Field(description="Full narrative analysis")
    extracted_metrics: dict[str, int] = Field(
        default_factory=dict, description="Metrics extracted from narrative"
    )
    key_findings: list[str] = Field(default_factory=list, description="Key findings from analysis")
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)

    @computed_field
    @property
    def primary_score(self) -> Optional[int]:
        """Primary score if available in extracted metrics"""
        return next(iter(self.extracted_metrics.values()), None)


class RiskAgentResult(BaseAgentResult):
    """Result for risk assessment agents"""

    risk_level: RiskLevel
    risk_factors: list[dict[str, Any]] = Field(
        default_factory=list, description="Identified risk factors"
    )
    risk_score: int = Field(ge=0, le=100, description="Numeric risk score")
    mitigation_strategies: list[str] = Field(default_factory=list)
    reasoning: str


class ResourceAgentResult(BaseAgentResult):
    """Result for resource allocation agents"""

    resource_score: int = Field(ge=0, le=100)
    required_resources: list[dict[str, Any]] = Field(default_factory=list)
    capacity_assessment: str
    reasoning: str


class StageDecision(BaseModel):
    """Decision made by a stage"""

    outcome: DecisionOutcome
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    contributing_factors: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AggregatedResult(BaseModel):
    """Aggregated results from multiple agents"""

    results: list[BaseAgentResult]
    metrics: dict[str, float] = Field(
        default_factory=dict, description="Computed aggregate metrics"
    )
    metadata: dict[str, Any] = Field(default_factory=dict)
    validation_errors: list[str] = Field(default_factory=list)

    @computed_field
    @property
    def success_count(self) -> int:
        """Number of successful agent evaluations"""
        return sum(1 for r in self.results if r.status == EvaluationStatus.SUCCESS)

    @computed_field
    @property
    def failure_count(self) -> int:
        """Number of failed agent evaluations"""
        return sum(1 for r in self.results if r.status == EvaluationStatus.FAILED)

    @computed_field
    @property
    def average_execution_time(self) -> float:
        """Average execution time across agents"""
        if not self.results:
            return 0.0
        return sum(r.execution_time_ms for r in self.results) / len(self.results)


class StageResult(BaseModel):
    """Result from a complete stage execution"""

    stage_name: str
    decision: StageDecision
    aggregated_results: AggregatedResult
    execution_metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @computed_field
    @property
    def total_execution_time_ms(self) -> float:
        """Total time for stage execution"""
        return sum(r.execution_time_ms for r in self.aggregated_results.results)


class QualificationResult(BaseModel):
    """Final result from the qualification pipeline"""

    final_decision: DecisionOutcome
    rejected_at_stage: Optional[str] = None
    stage_results: list[StageResult]
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @computed_field
    @property
    def total_execution_time_ms(self) -> float:
        """Total pipeline execution time"""
        return sum(s.total_execution_time_ms for s in self.stage_results)

    @computed_field
    @property
    def stages_completed(self) -> int:
        """Number of stages completed"""
        return len(self.stage_results)
