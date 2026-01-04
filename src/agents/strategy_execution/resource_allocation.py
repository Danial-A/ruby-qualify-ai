import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import ResourceAgent
from src.schemas.results import ResourceAgentResult
from src.protocols.agent import EvaluationStatus
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class ResourceAllocationAgent(ResourceAgent):
    """
    Evaluates resource requirements and capacity using LLM-based analysis.

    Assesses whether we have the necessary resources (people, time, expertise)
    to successfully deliver and support this engagement.
    Uses AI to understand nuanced resource scenarios.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "resource_allocation.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> ResourceAgentResult:
        """
        Evaluate resource requirements using LLM-based analysis.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            ResourceAgentResult with resource assessment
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
                f"Calling LLM for resource allocation assessment of {lead.company_name}"
            )
            response = await self.llm_client.create_completion(
                messages, temperature=self.config.temperature, max_tokens=self.config.max_tokens
            )
            self.logger.debug("LLM response received: %s chars", len(response))

            self.logger.debug("Parsing LLM response")
            parsed = self._parse_llm_response(response)
            self.logger.info("Parsed result - Score: %s/100", parsed["score"])

            return ResourceAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.SUCCESS,
                resource_score=parsed["score"],
                capacity_assessment=parsed["capacity"],
                resource_requirements=parsed["resource_requirements"],
                reasoning=parsed["reasoning"],
            )

        except Exception as e:
            self.logger.error("Resource allocation assessment failed: %s", str(e), exc_info=True)
            return ResourceAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.FAILED,
                resource_score=0,
                capacity_assessment="Assessment failed",
                resource_requirements=[],
                reasoning=f"Resource assessment failed: {str(e)}",
            )

    def _build_evaluation_prompt(self, lead: LeadData) -> str:
        """
        Build evaluation prompt with resource data.

        Returns:
            Formatted prompt string
        """
        prompt_parts = [
            f"COMPANY: {lead.company_name}",
            f"INDUSTRY: {lead.industry}",
            f"COMPANY SIZE: {lead.company_size} employees",
            "",
        ]

        if lead.resource_needs:
            prompt_parts.append("STATED RESOURCE NEEDS:")
            for need in lead.resource_needs:
                prompt_parts.append(f"- {need}")
        else:
            prompt_parts.append("STATED RESOURCE NEEDS: None explicitly stated")

        if lead.timeline:
            prompt_parts.append(f"\nTIMELINE: {lead.timeline}")

        if lead.integration_requirements:
            prompt_parts.append(
                f"\nINTEGRATION REQUIREMENTS: {len(lead.integration_requirements)} systems"
            )
            for integration in lead.integration_requirements[:5]:
                prompt_parts.append(f"- {integration}")

        if lead.compliance_requirements:
            prompt_parts.append(
                f"\nCOMPLIANCE REQUIREMENTS: {len(lead.compliance_requirements)} standards"
            )
            for compliance in lead.compliance_requirements[:3]:
                prompt_parts.append(f"- {compliance}")

        if lead.tech_stack:
            prompt_parts.append(f"\nTECH STACK COMPLEXITY: {len(lead.tech_stack)} technologies")

        prompt_parts.append(
            "\nProvide your resource allocation assessment following the format specified in the system prompt."
        )

        return "\n".join(prompt_parts)

    def _parse_llm_response(self, response: str) -> dict[str, Any]:
        """
        Parse LLM response to extract resource assessment.

        Args:
            response: Raw LLM response text

        Returns:
            Dictionary with parsed fields
        """
        score_match = re.search(r"SCORE:\s*(\d+)", response, re.IGNORECASE)
        score = int(score_match.group(1)) if score_match else 70

        capacity_match = re.search(
            r"CAPACITY:\s*(.+?)(?=REASONING:|RESOURCE_REQUIREMENTS:|$)",
            response,
            re.IGNORECASE | re.DOTALL,
        )
        capacity = (
            capacity_match.group(1).strip()
            if capacity_match
            else "Resource capacity assessment unavailable"
        )

        reasoning_match = re.search(
            r"REASONING:\s*(.+?)(?=RESOURCE_REQUIREMENTS:|CONFIDENCE:|$)",
            response,
            re.IGNORECASE | re.DOTALL,
        )
        reasoning = reasoning_match.group(1).strip() if reasoning_match else "No reasoning provided"

        requirements_match = re.search(
            r"RESOURCE_REQUIREMENTS:\s*\[(.+?)\]", response, re.IGNORECASE | re.DOTALL
        )
        if requirements_match:
            requirements_text = requirements_match.group(1)
            resource_requirements = [r.strip() for r in requirements_text.split(",") if r.strip()]
        else:
            resource_requirements = ["Standard implementation resources"]

        return {
            "score": score,
            "capacity": capacity,
            "reasoning": reasoning,
            "resource_requirements": resource_requirements,
        }
