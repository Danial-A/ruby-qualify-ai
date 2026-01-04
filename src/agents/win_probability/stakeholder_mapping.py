import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import NarrativeAgent
from src.schemas.results import NarrativeAgentResult
from src.protocols.agent import EvaluationStatus
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class StakeholderMappingAgent(NarrativeAgent):
    """
    Maps organizational stakeholders and political dynamics.

    Analyzes decision-makers, champions, blockers, and overall
    political landscape to assess deal navigation complexity.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "stakeholder_mapping.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> NarrativeAgentResult:
        """
        Generate stakeholder mapping analysis using LLM.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            NarrativeAgentResult with stakeholder analysis
        """
        try:
            # Get prompts from config
            system_prompt = self.config.system_prompt
            user_content = self._build_stakeholder_prompt(lead)

            self.logger.debug("System prompt: %s chars", len(system_prompt))
            self.logger.debug("User prompt: %s chars", len(user_content))

            # Call LLM
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ]

            response = await self.llm_client.create_completion(
                messages, temperature=self.config.temperature, max_tokens=self.config.max_tokens
            )

            # Extract metrics from narrative
            extracted_metrics = self._extract_metrics(response)

            # Extract key findings
            key_findings = self._extract_key_findings(response, lead)

            # Calculate confidence
            confidence = self._calculate_confidence(lead, response)

            return NarrativeAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,
                status=EvaluationStatus.SUCCESS,
                narrative=response,
                extracted_metrics=extracted_metrics,
                key_findings=key_findings,
                confidence=confidence,
            )

        except Exception:
            raise

    def _build_stakeholder_prompt(self, lead: LeadData) -> str:
        """Build structured prompt for stakeholder analysis"""
        # Format decision makers
        dm_list = []
        if lead.decision_makers:
            for dm in lead.decision_makers:
                dm_list.append(f"- {dm.name}, {dm.role}")
        dm_text = "\n".join(dm_list) if dm_list else "None identified"

        # Format champions
        champ_list = []
        if lead.champions:
            for ch in lead.champions:
                champ_list.append(f"- {ch.name}, {ch.role}")
        champ_text = "\n".join(champ_list) if champ_list else "None identified"

        # Format blockers
        block_list = []
        if lead.blockers:
            for bl in lead.blockers:
                block_list.append(f"- {bl.name}, {bl.role}")
        block_text = "\n".join(block_list) if block_list else "None identified"

        vendor_text = (
            ", ".join(lead.existing_vendor_relationships)
            if lead.existing_vendor_relationships
            else "None"
        )

        return f"""
Stakeholder Context:
Company: {lead.company_name}
Industry: {lead.industry}
Primary Contact: {lead.primary_contact or 'Not specified'}

Decision Makers:
{dm_text}

Champions:
{champ_text}

Blockers:
{block_text}

Existing Vendor Relationships: {vendor_text}

Provide a comprehensive stakeholder mapping analysis including:
1. Primary decision maker assessment
2. Champion strength and engagement level
3. Blocker identification and concerns
4. Overall political landscape

Remember to include: CHAMPION_STRENGTH_SCORE: <number>/100
"""

    def _extract_metrics(self, narrative: str) -> dict[str, int]:
        """Extract numeric metrics from narrative"""
        metrics = {}

        # Primary metric: CHAMPION_STRENGTH_SCORE
        match = re.search(r"CHAMPION_STRENGTH_SCORE:\s*(\d+)(?:/100)?", narrative, re.IGNORECASE)
        if match:
            metrics["champion_strength_score"] = int(match.group(1))

        # Additional metrics
        influence_match = re.search(r"INFLUENCE_LEVEL:\s*(\d+)(?:/10)?", narrative, re.IGNORECASE)
        if influence_match:
            # Normalize to 0-100 scale if it's out of 10
            value = int(influence_match.group(1))
            metrics["influence_level"] = value * 10 if value <= 10 else value

        return metrics

    def _extract_key_findings(self, narrative: str, lead: LeadData) -> list[str]:
        """Extract key stakeholder findings"""
        findings = []

        # Check for champion presence
        if lead.champions and len(lead.champions) > 0:
            findings.append(f"Identified {len(lead.champions)} champion(s)")
        else:
            findings.append("No clear champion identified - risk factor")

        # Check for blockers
        if lead.blockers and len(lead.blockers) > 0:
            findings.append(f"Identified {len(lead.blockers)} blocker(s) requiring mitigation")

        # Extract sentiment indicators from narrative
        if "strong champion" in narrative.lower() or "motivated" in narrative.lower():
            findings.append("Strong champion engagement detected")

        if "blocker" in narrative.lower() or "resistance" in narrative.lower():
            findings.append("Political resistance identified")

        if "favorable" in narrative.lower():
            findings.append("Favorable political landscape")
        elif "challenging" in narrative.lower() or "complex" in narrative.lower():
            findings.append("Complex political navigation required")

        return findings[:5]  # Limit to top 5

    def _calculate_confidence(self, lead: LeadData, narrative: str) -> float:
        """Calculate confidence based on stakeholder data completeness"""
        # Data completeness factors
        has_decision_makers = bool(lead.decision_makers)
        has_champions = bool(lead.champions)
        has_primary_contact = bool(lead.primary_contact)
        has_score = "CHAMPION_STRENGTH_SCORE" in narrative.upper()

        completeness_score = (
            sum([has_decision_makers, has_champions, has_primary_contact, has_score]) / 4
        )

        # Narrative depth
        narrative_length = len(narrative)
        depth_score = min(narrative_length / 800, 1.0)  # Target ~800 chars

        # Combined confidence
        confidence = (completeness_score * 0.6) + (depth_score * 0.4)

        return round(confidence, 2)
