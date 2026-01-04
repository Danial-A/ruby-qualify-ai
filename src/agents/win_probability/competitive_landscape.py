import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import ScoringAgent
from src.schemas.results import ScoredAgentResult
from src.protocols.agent import EvaluationStatus, DecisionOutcome
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class CompetitiveLandscapeAgent(ScoringAgent):
    """
    Evaluates competitive dynamics and positioning using LLM-based analysis.

    Assesses the competitive landscape, incumbent relationships,
    and our relative positioning against known competitors.
    Uses AI to understand nuanced competitive situations.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "competitive_landscape.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ScoredAgentResult:
        """
        Evaluate competitive landscape using LLM-based analysis.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            ScoredAgentResult with competitive assessment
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

            self.logger.info(
                f"Calling LLM for competitive landscape evaluation of {lead.company_name}"
            )
            response = await self.llm_client.create_completion(
                messages, temperature=self.config.temperature, max_tokens=self.config.max_tokens
            )
            self.logger.debug("LLM response received: %s chars", len(response))

            self.logger.debug("Parsing LLM response")
            parsed = self._parse_llm_response(response)
            self.logger.info(
                f"Parsed result - Score: {parsed['score']}/100, "
                f"Recommendation: {parsed['recommendation'].value}"
            )

            evidence = {
                "competitors": lead.competitors or [],
                "existing_vendor_relationships": lead.existing_vendor_relationships or [],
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
            self.logger.error("Competitive landscape evaluation failed: %s", str(e), exc_info=True)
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
        Build evaluation prompt with competitive data.

        Returns:
            Formatted prompt string
        """
        prompt_parts = [
            f"COMPANY: {lead.company_name}",
            f"INDUSTRY: {lead.industry}",
            f"COMPANY SIZE: {lead.company_size} employees",
            "",
        ]

        if lead.competitors:
            prompt_parts.append("KNOWN COMPETITORS:")
            for comp in lead.competitors:
                prompt_parts.append(f"- {comp}")
        else:
            prompt_parts.append("KNOWN COMPETITORS: None identified (greenfield opportunity)")

        if lead.existing_vendor_relationships:
            prompt_parts.append("\nEXISTING VENDOR RELATIONSHIPS:")
            for vendor in lead.existing_vendor_relationships:
                prompt_parts.append(f"- {vendor}")
        else:
            prompt_parts.append("\nEXISTING VENDOR RELATIONSHIPS: None")

        if lead.tech_stack:
            prompt_parts.append("\nCURRENT TECH STACK:")
            for tech in lead.tech_stack[:8]:
                prompt_parts.append(f"- {tech}")

        prompt_parts.append(
            "\nProvide your competitive landscape assessment following the format specified in the system prompt."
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
        score_match = re.search(r"SCORE:\s*(\d+)", response, re.IGNORECASE)
        score = int(score_match.group(1)) if score_match else 50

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
            else ("PROCEED" if score >= 60 else "REJECT")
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
        """Calculate confidence based on data availability"""
        has_competitors = bool(lead.competitors)
        has_vendors = bool(lead.existing_vendor_relationships)

        if has_competitors and has_vendors:
            return 0.95
        elif has_competitors or has_vendors:
            return 0.75
        else:
            return 0.50
