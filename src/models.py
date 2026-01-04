from typing import Optional, Any
from pydantic import BaseModel, Field


class Stakeholder(BaseModel):
    name: str
    role: str
    influence_level: Optional[int] = None
    notes: Optional[str] = None


class LeadData(BaseModel):
    company_name: str
    industry: str
    company_size: int
    funding_stage: str
    annual_revenue: Optional[float] = None
    growth_signals: Optional[list[str]] = None

    budget: Optional[float] = None
    deal_size_expected: Optional[float] = None
    pricing_sensitivity: Optional[str] = None

    tech_stack: list[str] = Field(default_factory=list)
    integration_requirements: Optional[list[str]] = None
    compliance_requirements: Optional[list[str]] = None

    primary_contact: Optional[str] = None
    decision_makers: list[Stakeholder] = Field(default_factory=list)
    champions: Optional[list[Stakeholder]] = None
    blockers: Optional[list[Stakeholder]] = None
    existing_vendor_relationships: Optional[list[str]] = None

    risks: Optional[list[str]] = None
    timeline: Optional[str] = None
    resource_needs: Optional[list[str]] = None

    competitors: Optional[list[str]] = None


class ScoringAgentResult(BaseModel):
    score: int = Field(ge=0, le=100)
    reasoning: str
    recommendation: str = Field(pattern="^(PROCEED|REJECT)$")


class MarketIntelligenceResult(BaseModel):
    market_fit_score: int = Field(ge=0, le=100)
    report: str


class StakeholderAnalysisResult(BaseModel):
    champion_strength_score: int = Field(ge=0, le=100)
    narrative: str
    has_strong_champion: bool


class RiskAgentResult(BaseModel):
    risk_level: str = Field(pattern="^(LOW|MEDIUM|HIGH)$")
    concerns: list[str]
    reasoning: str


class ResourceAgentResult(BaseModel):
    score: int = Field(ge=0, le=100)
    resource_requirements: list[str]
    reasoning: str


class StrategyAgentResult(BaseModel):
    strategy_score: int = Field(ge=0, le=100)
    playbook: str


class StageResult(BaseModel):
    stage: str
    decision: str = Field(pattern="^(PROCEED|REJECT|QUALIFIED)$")
    agent_results: list[Any]
    reasoning: str


class PipelineResult(BaseModel):
    final_decision: str = Field(pattern="^(QUALIFIED|REJECTED)$")
    rejected_at_stage: Optional[str] = None
    stage_results: list[StageResult]
    summary: str
