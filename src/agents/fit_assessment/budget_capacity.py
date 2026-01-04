import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import ScoringAgent
from src.schemas.results import ScoredAgentResult
from src.protocols.agent import EvaluationStatus, DecisionOutcome
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class BudgetCapacityAgent(ScoringAgent):
    """
    Evaluates financial capacity and budget alignment using LLM-based analysis.

    Assesses whether the lead has sufficient budget and financial
    resources to realistically purchase and implement the solution.
    Uses AI to understand nuanced financial situations and context.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "budget_capacity.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ScoredAgentResult:
        """
        Evaluate budget capacity using LLM-based analysis.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            ScoredAgentResult with budget capacity assessment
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

            self.logger.info("Calling LLM for budget capacity evaluation of %s", lead.company_name)
            response = await self.llm_client.create_completion(
                messages, temperature=self.config.temperature, max_tokens=self.config.max_tokens
            )
            self.logger.debug("LLM response received: %s chars", len(response))

            # Parse response
            self.logger.debug("Parsing LLM response")
            parsed = self._parse_llm_response(response)
            self.logger.info(
                f"Parsed result - Score: {parsed['score']}/100, "
                f"Recommendation: {parsed['recommendation'].value}"
            )

            # Build evidence
            evidence = {
                "budget": lead.budget,
                "deal_size_expected": lead.deal_size_expected,
                "funding_stage": lead.funding_stage,
                "annual_revenue": lead.annual_revenue,
                "pricing_sensitivity": lead.pricing_sensitivity,
                "raw_response": response[:500],
            }

            return ScoredAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.SUCCESS,
                score=parsed["score"],
                confidence=parsed["confidence"],
                reasoning=parsed["reasoning"],
                evidence=evidence,
                recommendation=parsed["recommendation"],
            )

        except Exception as e:
            self.logger.error("Budget capacity evaluation failed: %s", str(e), exc_info=True)
            return ScoredAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.FAILED,
                score=0,
                confidence=0.0,
                reasoning=f"Evaluation failed: {str(e)}",
                evidence={"error": str(e)},
                recommendation=DecisionOutcome.REJECT,
            )

    def _build_evaluation_prompt(self, lead: LeadData) -> str:
        """
        Build evaluation prompt with lead financial data.

        Returns:
            Formatted prompt string
        """
        prompt_parts = [
            f"COMPANY: {lead.company_name}",
            f"INDUSTRY: {lead.industry}",
            f"COMPANY SIZE: {lead.company_size} employees",
            "",
            "FINANCIAL INFORMATION:",
        ]

        if lead.budget:
            prompt_parts.append(f"- Stated Budget: ${lead.budget:,.0f}")
        else:
            prompt_parts.append("- Stated Budget: Not disclosed")

        if lead.deal_size_expected:
            prompt_parts.append(f"- Expected Deal Size: ${lead.deal_size_expected:,.0f}")
        else:
            prompt_parts.append("- Expected Deal Size: Not specified")

        if lead.budget and lead.deal_size_expected:
            ratio = lead.budget / lead.deal_size_expected
            prompt_parts.append(f"- Budget/Deal Ratio: {ratio:.2f}x")

        prompt_parts.append(f"\nFUNDING STAGE: {lead.funding_stage}")

        if lead.annual_revenue:
            prompt_parts.append(f"ANNUAL REVENUE: ${lead.annual_revenue:,.0f}")
            if lead.deal_size_expected:
                rev_ratio = (lead.deal_size_expected / lead.annual_revenue) * 100
                prompt_parts.append(f"Deal Size as % of Revenue: {rev_ratio:.1f}%")
        else:
            prompt_parts.append("ANNUAL REVENUE: Not disclosed")

        if lead.pricing_sensitivity:
            prompt_parts.append(f"\nPRICING SENSITIVITY: {lead.pricing_sensitivity}")

        if lead.growth_signals:
            prompt_parts.append("\nGROWTH SIGNALS:")
            for signal in lead.growth_signals[:5]:
                prompt_parts.append(f"- {signal}")

        if lead.risks:
            prompt_parts.append("\nFINANCIAL RISKS:")
            financial_risks = [
                r
                for r in lead.risks
                if any(word in r.lower() for word in ["budget", "financial", "cash", "funding"])
            ]
            for risk in financial_risks[:3]:
                prompt_parts.append(f"- {risk}")

        prompt_parts.append(
            "\nProvide your budget capacity assessment following the format specified in the system prompt."
        )

        return "\n".join(prompt_parts)

    def _parse_llm_response(self, response: str) -> dict[str, Any]:
        """
        Parse LLM response to extract score, reasoning, and recommendation.

        Args:
            response: Raw LLM response text

        Returns:
            Dictionary with parsed fields
        """
        # Extract score
        score_match = re.search(r"SCORE:\s*(\d+)", response, re.IGNORECASE)
        score = int(score_match.group(1)) if score_match else 50

        # Extract reasoning
        reasoning_match = re.search(
            r"REASONING:\s*(.+?)(?=RECOMMENDATION:|CONFIDENCE:|KEY_FACTORS:|$)",
            response,
            re.IGNORECASE | re.DOTALL,
        )
        reasoning = reasoning_match.group(1).strip() if reasoning_match else "No reasoning provided"

        recommendation_match = re.search(
            r"RECOMMENDATION:\s*(PROCEED|REJECT)", response, re.IGNORECASE
        )
        recommendation_str = (
            recommendation_match.group(1).upper()
            if recommendation_match
            else ("PROCEED" if score >= 70 else "REJECT")
        )
        recommendation = (
            DecisionOutcome.PROCEED if recommendation_str == "PROCEED" else DecisionOutcome.REJECT
        )

        confidence_match = re.search(r"CONFIDENCE:\s*(0?\.\d+|1\.0)", response, re.IGNORECASE)
        confidence = float(confidence_match.group(1)) if confidence_match else 0.8

        return {
            "score": score,
            "reasoning": reasoning,
            "recommendation": recommendation,
            "confidence": confidence,
        }

    def _calculate_confidence(self, lead: LeadData, score: int = None) -> float:
        """
        Calculate confidence based on data completeness.

        Args:
            lead: Lead data
            score: Optional score (not used, for compatibility)

        Returns:
            Confidence score between 0 and 1
        """
        confidence = 0.5

        if lead.budget:
            confidence += 0.15
        if lead.deal_size_expected:
            confidence += 0.15
        if lead.annual_revenue:
            confidence += 0.1
        if lead.funding_stage:
            confidence += 0.1

        return min(confidence, 1.0)
