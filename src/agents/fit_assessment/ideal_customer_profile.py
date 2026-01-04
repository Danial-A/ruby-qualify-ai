import json
import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import ScoringAgent
from src.schemas.results import ScoredAgentResult
from src.protocols.agent import EvaluationStatus, DecisionOutcome
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config
from src.schemas.agent_outputs import ScoringAgentOutput


class IdealCustomerProfileAgent(ScoringAgent):
    """
    Evaluates whether a lead matches the Ideal Customer Profile (ICP).

    Assesses company size, industry, funding stage, and growth signals
    to determine strategic fit with target customer segments.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        self.config = load_agent_config(__file__, "icp_agent.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ScoredAgentResult:
        """
        Evaluate ICP fit using LLM-based analysis.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            ScoredAgentResult with ICP fit assessment
        """
        try:
            # Get prompts from config
            system_prompt = self.config.system_prompt
            user_content = self._build_evaluation_prompt(lead)

            self.logger.debug("System prompt: %s chars", len(system_prompt))
            self.logger.debug("User prompt: %s chars", len(user_content))

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ]

            self.logger.info("Calling LLM for ICP evaluation of %s", lead.company_name)

            response_format = ScoringAgentOutput if self.config.response_format_class else None

            response = await self.llm_client.create_completion(
                messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                response_format=response_format,
            )

            if isinstance(response, ScoringAgentOutput):
                self.logger.info(
                    "Structured output - Score: %s/100, Recommendation: %s",
                    response.score,
                    response.recommendation,
                )
                parsed = {
                    "score": response.score,
                    "reasoning": response.reasoning,
                    "recommendation": (
                        DecisionOutcome.PROCEED
                        if response.recommendation == "PROCEED"
                        else DecisionOutcome.REJECT
                    ),
                    "confidence": response.confidence,
                }
            else:
                self.logger.debug("LLM response received: %s chars", len(response))
                self.logger.debug("Parsing LLM response")
                parsed = self._parse_llm_response(response)
                self.logger.info(
                    f"Parsed result - Score: {parsed['score']}/100, "
                    f"Recommendation: {parsed['recommendation'].value}"
                )

            if isinstance(response, ScoringAgentOutput):
                evidence = {
                    "company_size": lead.company_size,
                    "industry": lead.industry,
                    "funding_stage": lead.funding_stage,
                    "growth_signals": lead.growth_signals or [],
                    "key_factors": response.key_factors,
                    "structured_output": True,
                }
            else:
                evidence = {
                    "company_size": lead.company_size,
                    "industry": lead.industry,
                    "funding_stage": lead.funding_stage,
                    "growth_signals": lead.growth_signals or [],
                    "raw_response": response[:500],
                    "structured_output": False,
                }

            return ScoredAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,  # Set by base class
                status=EvaluationStatus.SUCCESS,
                score=parsed["score"],
                confidence=self._calculate_confidence(lead, parsed["score"]),
                reasoning=parsed["reasoning"],
                evidence=evidence,
                recommendation=parsed["recommendation"],
            )

        except Exception:
            raise

    def _build_evaluation_prompt(self, lead: LeadData) -> str:
        """Build evaluation prompt using config template."""
        revenue_str = f"${lead.annual_revenue:,.0f}" if lead.annual_revenue else "Not disclosed"
        growth_str = ", ".join(lead.growth_signals) if lead.growth_signals else "None provided"
        return self.config.user_template.format(
            company_name=lead.company_name,
            industry=lead.industry,
            company_size=lead.company_size,
            funding_stage=lead.funding_stage,
            annual_revenue=revenue_str,
            growth_signals=growth_str,
        )

    def _parse_llm_response(self, response: str) -> dict[str, Any]:
        """
        Parse LLM response into structured format.

        Expected JSON format:
        {
            "score": <int 0-100>,
            "reasoning": "<string>",
            "recommendation": "PROCEED" or "REJECT"
        }
        """
        json_match = re.search(r"\{[^}]+\}", response, re.DOTALL)
        if not json_match:
            raise ValueError("Could not find JSON in LLM response")

        parsed = json.loads(json_match.group(0))

        if "score" not in parsed or "reasoning" not in parsed or "recommendation" not in parsed:
            raise ValueError("Missing required fields in LLM response")
        rec_str = parsed["recommendation"].upper()
        if rec_str == "PROCEED":
            parsed["recommendation"] = DecisionOutcome.PROCEED
        elif rec_str == "REJECT":
            parsed["recommendation"] = DecisionOutcome.REJECT
        else:
            raise ValueError(f"Invalid recommendation: {rec_str}")

        return parsed

    def _calculate_confidence(self, lead: LeadData, score: int) -> float:
        """
        Calculate confidence based on data completeness and score clarity.

        Higher confidence when:
        - More data fields are populated
        - Score is clearly above or below threshold (not borderline)
        """
        total_fields = 6
        populated_fields = sum(
            [
                bool(lead.company_name),
                bool(lead.industry),
                bool(lead.company_size),
                bool(lead.funding_stage),
                bool(lead.annual_revenue),
                bool(lead.growth_signals),
            ]
        )
        completeness = populated_fields / total_fields

        threshold = 70
        distance_from_threshold = abs(score - threshold)
        clarity = min(distance_from_threshold / 30, 1.0)
        confidence = (completeness * 0.6) + (clarity * 0.4)

        return round(confidence, 2)
