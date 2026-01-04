import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import ScoringAgent
from src.schemas.results import ScoredAgentResult
from src.protocols.agent import EvaluationStatus, DecisionOutcome
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class TechnicalCompatibilityAgent(ScoringAgent):
    """
    Evaluates technical fit and integration complexity using LLM-based analysis.

    Assesses technology stack alignment, integration requirements,
    and technical implementation feasibility.
    Uses AI to understand nuanced technical architectures.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "technical_compatibility.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ScoredAgentResult:
        """
        Evaluate technical compatibility using LLM-based analysis.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            ScoredAgentResult with technical compatibility assessment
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
                f"Calling LLM for technical compatibility evaluation of {lead.company_name}"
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
                "tech_stack": lead.tech_stack or [],
                "integration_requirements": lead.integration_requirements or [],
                "compliance_requirements": lead.compliance_requirements or [],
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
            self.logger.error(
                "Technical compatibility evaluation failed: %s", str(e), exc_info=True
            )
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
        Build evaluation prompt with technical data.

        Returns:
            Formatted prompt string
        """
        prompt_parts = [
            f"COMPANY: {lead.company_name}",
            f"INDUSTRY: {lead.industry}",
            f"COMPANY SIZE: {lead.company_size} employees",
            "",
        ]

        if lead.tech_stack:
            prompt_parts.append("CURRENT TECHNOLOGY STACK:")
            for tech in lead.tech_stack:
                prompt_parts.append(f"- {tech}")
        else:
            prompt_parts.append("CURRENT TECHNOLOGY STACK: Not disclosed")

        if lead.integration_requirements:
            prompt_parts.append("\nREQUIRED INTEGRATIONS:")
            for integration in lead.integration_requirements:
                prompt_parts.append(f"- {integration}")
        else:
            prompt_parts.append("\nREQUIRED INTEGRATIONS: None specified")

        if lead.compliance_requirements:
            prompt_parts.append("\nCOMPLIANCE REQUIREMENTS:")
            for compliance in lead.compliance_requirements:
                prompt_parts.append(f"- {compliance}")
        else:
            prompt_parts.append("\nCOMPLIANCE REQUIREMENTS: None specified")

        prompt_parts.append(
            "\nProvide your technical compatibility assessment following the format specified in the system prompt."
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
        has_tech_stack = bool(lead.tech_stack)
        has_integrations = bool(lead.integration_requirements)
        has_compliance = bool(lead.compliance_requirements)

        if has_tech_stack and has_integrations and has_compliance:
            return 1.0
        elif has_tech_stack and (has_integrations or has_compliance):
            return 0.85
        elif has_tech_stack:
            return 0.70
        else:
            return 0.50
