from typing import Any
from statistics import mean, stdev

from src.schemas.results import BaseAgentResult, AggregatedResult, ScoredAgentResult
from src.protocols.agent import EvaluationStatus


class ResultValidator:
    """Validates individual agent results"""

    def validate(self, result: BaseAgentResult) -> list[str]:
        """
        Validate a result and return list of validation errors.
        Empty list means validation passed.
        """
        errors = []

        if not result.agent_id:
            errors.append("Missing agent_id")

        if not result.agent_name:
            errors.append("Missing agent_name")

        if result.execution_time_ms < 0:
            errors.append("Negative execution time")

        if result.status == EvaluationStatus.FAILED and not result.error_message:
            errors.append("Failed status without error message")

        # Type-specific validation
        if isinstance(result, ScoredAgentResult):
            if not (0 <= result.score <= 100):
                errors.append(f"Score {result.score} out of valid range [0, 100]")
            if not (0.0 <= result.confidence <= 1.0):
                errors.append(f"Confidence {result.confidence} out of valid range [0.0, 1.0]")

        return errors


class ResultAggregatorImpl:
    """Aggregates and enriches agent results"""

    def __init__(self, validators: list[ResultValidator] | None = None):
        self.validators = validators or [ResultValidator()]

    def aggregate(self, results: list[BaseAgentResult]) -> AggregatedResult:
        """
        Aggregate agent results with validation and metric extraction.

        Args:
            results: List of agent evaluation results

        Returns:
            AggregatedResult with validated and enriched data
        """
        # Validate all results
        validation_errors = []
        for result in results:
            for validator in self.validators:
                errors = validator.validate(result)
                if errors:
                    validation_errors.extend([f"{result.agent_id}: {error}" for error in errors])

        # Extract metrics
        metrics = self._extract_metrics(results)

        # Build metadata
        metadata = self._build_metadata(results)

        return AggregatedResult(
            results=results, metrics=metrics, metadata=metadata, validation_errors=validation_errors
        )

    def _extract_metrics(self, results: list[BaseAgentResult]) -> dict[str, float]:
        """Extract aggregate metrics from results"""
        metrics = {}

        # Success rate
        total = len(results)
        successful = sum(1 for r in results if r.status == EvaluationStatus.SUCCESS)
        metrics["success_rate"] = successful / total if total > 0 else 0.0

        # Execution time stats
        exec_times = [r.execution_time_ms for r in results]
        if exec_times:
            metrics["avg_execution_time_ms"] = mean(exec_times)
            metrics["max_execution_time_ms"] = max(exec_times)
            metrics["min_execution_time_ms"] = min(exec_times)
            if len(exec_times) > 1:
                metrics["execution_time_stdev"] = stdev(exec_times)

        # Score-based metrics
        scored_results = [r for r in results if isinstance(r, ScoredAgentResult)]
        if scored_results:
            scores = [r.score for r in scored_results]
            metrics["avg_score"] = mean(scores)
            metrics["min_score"] = min(scores)
            metrics["max_score"] = max(scores)
            if len(scores) > 1:
                metrics["score_stdev"] = stdev(scores)

            # Confidence metrics
            confidences = [r.confidence for r in scored_results]
            metrics["avg_confidence"] = mean(confidences)
            metrics["min_confidence"] = min(confidences)

        return metrics

    def _build_metadata(self, results: list[BaseAgentResult]) -> dict[str, Any]:
        """Build metadata about the aggregation"""
        return {
            "total_agents": len(results),
            "successful_agents": sum(1 for r in results if r.status == EvaluationStatus.SUCCESS),
            "failed_agents": sum(1 for r in results if r.status == EvaluationStatus.FAILED),
            "partial_agents": sum(1 for r in results if r.status == EvaluationStatus.PARTIAL),
            "agent_ids": [r.agent_id for r in results],
            "agent_names": [r.agent_name for r in results],
        }


class MetricExtractor:
    """Utility for extracting specific metrics from results"""

    @staticmethod
    def extract_scores(results: list[BaseAgentResult]) -> dict[str, int]:
        """Extract all scores keyed by agent ID"""
        scores = {}
        for result in results:
            if isinstance(result, ScoredAgentResult):
                scores[result.agent_id] = result.score
        return scores

    @staticmethod
    def extract_confidences(results: list[BaseAgentResult]) -> dict[str, float]:
        """Extract all confidence values keyed by agent ID"""
        confidences = {}
        for result in results:
            if hasattr(result, "confidence"):
                confidences[result.agent_id] = result.confidence
        return confidences

    @staticmethod
    def extract_evidence(results: list[BaseAgentResult]) -> dict[str, dict[str, Any]]:
        """Extract all evidence keyed by agent ID"""
        evidence = {}
        for result in results:
            if isinstance(result, ScoredAgentResult):
                evidence[result.agent_id] = result.evidence
        return evidence
