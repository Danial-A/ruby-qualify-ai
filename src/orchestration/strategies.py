from abc import ABC, abstractmethod
from typing import Any
from statistics import mean

from src.protocols.agent import DecisionOutcome, RiskLevel
from src.schemas.results import (
    BaseAgentResult,
    ScoredAgentResult,
    NarrativeAgentResult,
    RiskAgentResult,
    ResourceAgentResult,
    StageDecision,
)


class BaseEvaluationStrategy(ABC):
    """Base class for evaluation strategies"""

    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}

    @abstractmethod
    def evaluate(self, results: list[BaseAgentResult]) -> StageDecision:
        """Apply decision logic to agent results"""
        pass

    def _extract_scores(self, results: list[BaseAgentResult]) -> list[int]:
        """Extract numeric scores from results"""
        scores = []
        for result in results:
            if isinstance(result, ScoredAgentResult):
                scores.append(result.score)
            elif isinstance(result, NarrativeAgentResult) and result.primary_score:
                scores.append(result.primary_score)
            elif isinstance(result, (RiskAgentResult, ResourceAgentResult)):
                scores.append(getattr(result, "risk_score", getattr(result, "resource_score", 0)))
        return scores

    def _calculate_confidence(self, results: list[BaseAgentResult]) -> float:
        """Calculate overall confidence from agent results"""
        confidences = []
        for result in results:
            if hasattr(result, "confidence"):
                confidences.append(result.confidence)
        return mean(confidences) if confidences else 1.0


class UnanimousApprovalStrategy(BaseEvaluationStrategy):
    """
    All agents must meet or exceed threshold.
    Used for Fit Assessment stage.
    """

    def __init__(self, threshold: int = 70):
        super().__init__({"threshold": threshold})
        self.threshold = threshold

    def evaluate(self, results: list[BaseAgentResult]) -> StageDecision:
        scores = self._extract_scores(results)

        if not scores:
            return StageDecision(
                outcome=DecisionOutcome.REJECT,
                confidence=0.0,
                reasoning="No valid scores available for evaluation",
                contributing_factors={"error": "missing_scores"},
            )

        all_pass = all(score >= self.threshold for score in scores)
        failing_scores = [s for s in scores if s < self.threshold]

        if all_pass:
            return StageDecision(
                outcome=DecisionOutcome.PROCEED,
                confidence=self._calculate_confidence(results),
                reasoning=f"All criteria met. Scores: {scores} (threshold: {self.threshold})",
                contributing_factors={
                    "scores": scores,
                    "threshold": self.threshold,
                    "min_score": min(scores),
                    "avg_score": mean(scores),
                },
            )
        else:
            return StageDecision(
                outcome=DecisionOutcome.REJECT,
                confidence=self._calculate_confidence(results),
                reasoning=f"Failed to meet threshold. Failing scores: {failing_scores} (threshold: {self.threshold})",
                contributing_factors={
                    "scores": scores,
                    "threshold": self.threshold,
                    "failing_scores": failing_scores,
                    "failure_count": len(failing_scores),
                },
            )


class WeightedAverageStrategy(BaseEvaluationStrategy):
    """
    Weighted average must meet threshold AND no individual score below floor.
    Used for Win Probability stage.
    """

    def __init__(
        self,
        average_threshold: int = 75,
        minimum_floor: int = 60,
        weights: dict[str, float] | None = None,
    ):
        super().__init__(
            {
                "average_threshold": average_threshold,
                "minimum_floor": minimum_floor,
                "weights": weights,
            }
        )
        self.average_threshold = average_threshold
        self.minimum_floor = minimum_floor
        self.weights = weights or {}

    def evaluate(self, results: list[BaseAgentResult]) -> StageDecision:
        scores = self._extract_scores(results)

        if not scores:
            return StageDecision(
                outcome=DecisionOutcome.REJECT,
                confidence=0.0,
                reasoning="No valid scores available for evaluation",
                contributing_factors={"error": "missing_scores"},
            )

        # Calculate weighted or simple average
        if self.weights:
            weighted_sum = sum(
                score * self.weights.get(result.agent_id, 1.0)
                for score, result in zip(scores, results)
            )
            total_weight = sum(self.weights.get(r.agent_id, 1.0) for r in results)
            avg_score = weighted_sum / total_weight if total_weight > 0 else 0
        else:
            avg_score = mean(scores)

        min_score = min(scores)

        meets_average = avg_score >= self.average_threshold
        meets_floor = min_score >= self.minimum_floor

        if meets_average and meets_floor:
            return StageDecision(
                outcome=DecisionOutcome.PROCEED,
                confidence=self._calculate_confidence(results),
                reasoning=(
                    f"Win probability acceptable. Average: {avg_score:.1f} "
                    f"(>= {self.average_threshold}), Min: {min_score} (>= {self.minimum_floor})"
                ),
                contributing_factors={
                    "scores": scores,
                    "average_score": avg_score,
                    "min_score": min_score,
                    "average_threshold": self.average_threshold,
                    "minimum_floor": self.minimum_floor,
                },
            )
        else:
            reasons = []
            if not meets_average:
                reasons.append(f"Average {avg_score:.1f} below threshold {self.average_threshold}")
            if not meets_floor:
                reasons.append(f"Minimum score {min_score} below floor {self.minimum_floor}")

            return StageDecision(
                outcome=DecisionOutcome.REJECT,
                confidence=self._calculate_confidence(results),
                reasoning=f"Failed win probability assessment. {'; '.join(reasons)}",
                contributing_factors={
                    "scores": scores,
                    "average_score": avg_score,
                    "min_score": min_score,
                    "failures": reasons,
                },
            )


class MultiCriteriaStrategy(BaseEvaluationStrategy):
    """
    Multiple independent criteria must all be met.
    Used for Strategy Execution stage.
    """

    def __init__(
        self,
        risk_threshold: RiskLevel = RiskLevel.MEDIUM,
        resource_threshold: int = 70,
        strategy_threshold: int = 70,
    ):
        super().__init__(
            {
                "risk_threshold": risk_threshold,
                "resource_threshold": resource_threshold,
                "strategy_threshold": strategy_threshold,
            }
        )
        self.risk_threshold = risk_threshold
        self.resource_threshold = resource_threshold
        self.strategy_threshold = strategy_threshold

    def evaluate(self, results: list[BaseAgentResult]) -> StageDecision:
        # Extract specific result types
        risk_result = next((r for r in results if isinstance(r, RiskAgentResult)), None)
        resource_result = next((r for r in results if isinstance(r, ResourceAgentResult)), None)
        strategy_result = next((r for r in results if isinstance(r, NarrativeAgentResult)), None)

        if not all([risk_result, resource_result, strategy_result]):
            return StageDecision(
                outcome=DecisionOutcome.REJECT,
                confidence=0.0,
                reasoning="Missing required agent results for multi-criteria evaluation",
                contributing_factors={"error": "incomplete_results"},
            )

        # Check each criterion
        risk_acceptable = self._is_risk_acceptable(risk_result)
        resource_acceptable = resource_result.resource_score >= self.resource_threshold
        strategy_acceptable = (
            strategy_result.primary_score >= self.strategy_threshold
            if strategy_result.primary_score
            else False
        )

        all_criteria_met = risk_acceptable and resource_acceptable and strategy_acceptable

        if all_criteria_met:
            return StageDecision(
                outcome=DecisionOutcome.QUALIFIED,
                confidence=self._calculate_confidence(results),
                reasoning=(
                    f"Clear path to close identified. Risk: {risk_result.risk_level.value}, "
                    f"Resources: {resource_result.resource_score} (>= {self.resource_threshold}), "
                    f"Strategy: {strategy_result.primary_score} (>= {self.strategy_threshold})"
                ),
                contributing_factors={
                    "risk_level": risk_result.risk_level.value,
                    "risk_score": risk_result.risk_score,
                    "resource_score": resource_result.resource_score,
                    "strategy_score": strategy_result.primary_score,
                    "all_criteria_met": True,
                },
            )
        else:
            failures = []
            if not risk_acceptable:
                failures.append(f"Risk level too high ({risk_result.risk_level.value})")
            if not resource_acceptable:
                failures.append(
                    f"Resource score {resource_result.resource_score} "
                    f"below threshold {self.resource_threshold}"
                )
            if not strategy_acceptable:
                failures.append(
                    f"Strategy score {strategy_result.primary_score} "
                    f"below threshold {self.strategy_threshold}"
                )

            return StageDecision(
                outcome=DecisionOutcome.REJECT,
                confidence=self._calculate_confidence(results),
                reasoning=f"Failed strategy & execution assessment. {'; '.join(failures)}",
                contributing_factors={
                    "risk_level": risk_result.risk_level.value,
                    "resource_score": resource_result.resource_score,
                    "strategy_score": strategy_result.primary_score,
                    "failures": failures,
                },
            )

    def _is_risk_acceptable(self, risk_result: RiskAgentResult) -> bool:
        """Check if risk level is acceptable"""
        risk_order = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2}
        return risk_order[risk_result.risk_level] <= risk_order[self.risk_threshold]
