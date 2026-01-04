"""Pydantic models for structured LLM outputs from agents.

These models define the exact JSON schema that LLMs should return,
enabling OpenAI's structured output feature for reliable parsing.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class ScoringAgentOutput(BaseModel):
    """Structured output for scoring agents (ICP, Budget, Competition, Technical)."""

    score: int = Field(..., ge=0, le=100, description="Evaluation score from 0-100")

    reasoning: str = Field(
        ..., min_length=50, description="Detailed explanation of the score with specific evidence"
    )

    recommendation: str = Field(
        ..., pattern="^(PROCEED|REJECT)$", description="Final recommendation: PROCEED or REJECT"
    )

    confidence: float = Field(
        default=0.8, ge=0.0, le=1.0, description="Confidence level in the assessment (0.0-1.0)"
    )

    key_factors: list[str] = Field(
        default_factory=list, description="List of key factors that influenced the score"
    )

    @field_validator("score")
    @classmethod
    def validate_score(cls, v: int) -> int:
        """Ensure score is within valid range."""
        if not 0 <= v <= 100:
            raise ValueError("Score must be between 0 and 100")
        return v


class NarrativeAgentOutput(BaseModel):
    """Structured output for narrative agents (Market Intelligence, Stakeholder, Strategy)."""

    narrative: str = Field(
        ..., min_length=200, description="Comprehensive narrative analysis (2-4 paragraphs)"
    )

    score: int = Field(..., ge=0, le=100, description="Quantitative score embedded in the analysis")

    key_insights: list[str] = Field(
        ..., min_items=3, max_items=8, description="List of 3-8 key insights or findings"
    )

    metrics: dict[str, int | float | str] = Field(
        default_factory=dict, description="Extracted metrics and data points"
    )

    confidence: float = Field(
        default=0.8, ge=0.0, le=1.0, description="Confidence level in the assessment"
    )

    recommendations: list[str] = Field(
        default_factory=list, description="Specific actionable recommendations"
    )


class RiskAgentOutput(BaseModel):
    """Structured output for risk assessment agent."""

    risk_level: str = Field(
        ..., pattern="^(LOW|MEDIUM|HIGH)$", description="Overall risk level: LOW, MEDIUM, or HIGH"
    )

    risk_score: int = Field(
        ..., ge=0, le=100, description="Quantitative risk score (0=no risk, 100=maximum risk)"
    )

    risk_factors: list[dict[str, str]] = Field(
        ...,
        min_items=1,
        description="List of identified risks with category, severity, and description",
    )

    mitigation_strategies: list[str] = Field(
        ..., min_items=1, description="Recommended mitigation strategies for identified risks"
    )

    reasoning: str = Field(
        ..., min_length=100, description="Detailed reasoning for the risk assessment"
    )

    confidence: float = Field(
        default=0.8, ge=0.0, le=1.0, description="Confidence level in the risk assessment"
    )

    @field_validator("risk_factors")
    @classmethod
    def validate_risk_factors(cls, v: list[dict]) -> list[dict]:
        """Ensure each risk factor has required fields."""
        for risk in v:
            if not all(k in risk for k in ["category", "severity", "description"]):
                raise ValueError("Each risk factor must have category, severity, and description")
        return v


class ResourceAgentOutput(BaseModel):
    """Structured output for resource allocation agent."""

    resource_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Resource feasibility score (100=low resource needs, 0=excessive)",
    )

    required_resources: list[dict[str, str]] = Field(
        ...,
        min_items=1,
        description="List of required resources with type, quantity, and description",
    )

    capacity_assessment: str = Field(
        ..., min_length=100, description="Assessment of our capacity to deliver"
    )

    timeline_estimate: Optional[str] = Field(
        default=None, description="Estimated timeline for resource allocation"
    )

    constraints: list[str] = Field(
        default_factory=list, description="Identified resource constraints or bottlenecks"
    )

    reasoning: str = Field(
        ..., min_length=100, description="Detailed reasoning for the resource assessment"
    )

    confidence: float = Field(
        default=0.8, ge=0.0, le=1.0, description="Confidence level in the assessment"
    )

    @field_validator("required_resources")
    @classmethod
    def validate_resources(cls, v: list[dict]) -> list[dict]:
        """Ensure each resource has required fields."""
        for resource in v:
            if not all(k in resource for k in ["type", "description"]):
                raise ValueError("Each resource must have type and description")
        return v
