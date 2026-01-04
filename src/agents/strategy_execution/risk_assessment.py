import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import RiskAgent
from src.schemas.results import RiskAgentResult
from src.protocols.agent import EvaluationStatus, RiskLevel
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class RiskAssessmentAgent(RiskAgent):
    """
    Identifies and categorizes deal risks using LLM-based analysis.

    Evaluates organizational, financial, technical, and timeline risks
    to determine overall risk profile and mitigation requirements.
    Uses AI to understand nuanced risk scenarios.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "risk_assessment.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> RiskAgentResult:
        """
        Evaluate risks using LLM-based analysis.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            RiskAgentResult with risk assessment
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

            self.logger.info("Calling LLM for risk assessment of %s", lead.company_name)
            response = await self.llm_client.create_completion(
                messages, temperature=self.config.temperature, max_tokens=self.config.max_tokens
            )
            self.logger.debug("LLM response received: %s chars", len(response))

            self.logger.debug("Parsing LLM response")
            parsed = self._parse_llm_response(response)
            self.logger.info(
                f"Parsed result - Risk Level: {parsed['risk_level'].value}, "
                f"Risk Score: {parsed['risk_score']}/100"
            )

            return RiskAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.SUCCESS,
                risk_level=parsed["risk_level"],
                risk_factors=parsed["risk_factors"],
                risk_score=parsed["risk_score"],
                mitigation_strategies=parsed["mitigation_strategies"],
                reasoning=parsed["reasoning"],
            )

        except Exception as e:
            self.logger.error("Risk assessment failed: %s", str(e), exc_info=True)
            return RiskAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.FAILED,
                risk_level=RiskLevel.HIGH,
                risk_factors=[{"description": f"Evaluation failed: {str(e)}"}],
                risk_score=100,
                mitigation_strategies=[],
                reasoning=f"Risk assessment failed: {str(e)}",
            )

    def _build_evaluation_prompt(self, lead: LeadData) -> str:
        """
        Build evaluation prompt with risk data.

        Returns:
            Formatted prompt string
        """
        prompt_parts = [
            f"COMPANY: {lead.company_name}",
            f"INDUSTRY: {lead.industry}",
            f"COMPANY SIZE: {lead.company_size} employees",
            "",
        ]

        if lead.risks:
            prompt_parts.append("IDENTIFIED RISKS:")
            for risk in lead.risks:
                prompt_parts.append(f"- {risk}")
        else:
            prompt_parts.append("IDENTIFIED RISKS: None explicitly stated")

        if lead.timeline:
            prompt_parts.append(f"\nTIMELINE: {lead.timeline}")

        if lead.resource_needs:
            prompt_parts.append("\nRESOURCE REQUIREMENTS:")
            for need in lead.resource_needs:
                prompt_parts.append(f"- {need}")

        if lead.blockers:
            prompt_parts.append("\nPOTENTIAL BLOCKERS:")
            for blocker in lead.blockers:
                prompt_parts.append(
                    f"- {blocker.name} ({blocker.role}): {blocker.notes or 'No details'}"
                )

        prompt_parts.append(
            "\nProvide your risk assessment following the format specified in the system prompt."
        )

        return "\n".join(prompt_parts)

    def _parse_llm_response(self, response: str) -> dict[str, Any]:
        """
        Parse LLM response to extract risk assessment.

        Args:
            response: Raw LLM response text

        Returns:
            Dictionary with parsed fields
        """
        risk_level_match = re.search(r"RISK_LEVEL:\s*(LOW|MEDIUM|HIGH)", response, re.IGNORECASE)
        risk_level_str = risk_level_match.group(1).upper() if risk_level_match else "MEDIUM"
        risk_level = RiskLevel[risk_level_str]

        risk_score_match = re.search(r"RISK_SCORE:\s*(\d+)", response, re.IGNORECASE)
        risk_score = int(risk_score_match.group(1)) if risk_score_match else 50

        concerns_match = re.search(r"CONCERNS:\s*\[(.+?)\]", response, re.IGNORECASE | re.DOTALL)
        if concerns_match:
            concerns_text = concerns_match.group(1)
            risk_factors = [
                {"description": c.strip()} for c in concerns_text.split(",") if c.strip()
            ]
        else:
            risk_factors = [{"description": "No specific concerns identified"}]

        reasoning_match = re.search(
            r"REASONING:\s*(.+?)(?=MITIGATION_STRATEGIES:|CONFIDENCE:|$)",
            response,
            re.IGNORECASE | re.DOTALL,
        )
        reasoning = reasoning_match.group(1).strip() if reasoning_match else "No reasoning provided"

        mitigation_match = re.search(
            r"MITIGATION_STRATEGIES:\s*\[(.+?)\]", response, re.IGNORECASE | re.DOTALL
        )
        if mitigation_match:
            mitigation_text = mitigation_match.group(1)
            mitigation_strategies = [m.strip() for m in mitigation_text.split(",") if m.strip()]
        else:
            mitigation_strategies = []

        return {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "risk_factors": risk_factors,
            "reasoning": reasoning,
            "mitigation_strategies": mitigation_strategies,
        }
