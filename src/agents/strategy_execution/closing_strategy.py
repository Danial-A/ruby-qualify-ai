import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import NarrativeAgent
from src.schemas.results import NarrativeAgentResult
from src.protocols.agent import EvaluationStatus
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class ClosingStrategyAgent(NarrativeAgent):
    """
    Develops comprehensive closing strategy and execution playbook.

    Creates a phased approach to winning and closing the deal,
    including stakeholder engagement, value demonstration, and
    objection handling strategies.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "closing_strategy.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> NarrativeAgentResult:
        """
        Generate closing strategy using LLM.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context (may include previous stage results)

        Returns:
            NarrativeAgentResult with strategic playbook
        """
        try:
            # Get prompts from config
            system_prompt = self.config.system_prompt
            user_content = self._build_strategy_prompt(lead, context)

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

            # Extract key findings (strategic phases)
            key_findings = self._extract_strategic_phases(response)

            # Calculate confidence
            confidence = self._calculate_confidence(lead, response, context)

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

    def _build_strategy_prompt(self, lead: LeadData, context: dict[str, Any]) -> str:
        """Build comprehensive strategy prompt with context"""
        # Format stakeholders
        decision_makers = []
        if lead.decision_makers:
            for dm in lead.decision_makers:
                decision_makers.append(
                    f"- {dm.name}, {dm.role} (Influence: {dm.influence_level}/10)"
                )
        dm_text = "\n".join(decision_makers) if decision_makers else "Not identified"

        champions = []
        if lead.champions:
            for ch in lead.champions:
                champions.append(f"- {ch.name}, {ch.role}")
        champ_text = "\n".join(champions) if champions else "None identified"

        blockers = []
        if lead.blockers:
            for bl in lead.blockers:
                blockers.append(f"- {bl.name}, {bl.role}")
        block_text = "\n".join(blockers) if blockers else "None identified"

        # Format competitors and risks
        competitors_text = ", ".join(lead.competitors) if lead.competitors else "None identified"
        risks_text = "; ".join(lead.risks) if lead.risks else "None identified"

        # Format deal size
        deal_size_text = (
            f"${lead.deal_size_expected:,.0f}" if lead.deal_size_expected else "Not specified"
        )

        # Include context from previous stages if available
        context_summary = ""
        if context.get("previous_stage_results"):
            context_summary = "\n\nPrevious Stage Insights:\n"
            for stage_result in context.get("previous_stage_results", []):
                context_summary += f"- {stage_result.get('stage', 'Unknown')}: {stage_result.get('decision', 'Unknown')}\n"

        return f"""
Deal Context:
Company: {lead.company_name}
Industry: {lead.industry}
Size: {lead.company_size} employees
Deal Size: {deal_size_text}
Timeline: {lead.timeline}

Decision Makers:
{dm_text}

Champions:
{champ_text}

Blockers:
{block_text}

Competitors: {competitors_text}
Known Risks: {risks_text}
{context_summary}

Create a comprehensive 3-phase closing strategy that addresses:
1. Phase 1: Initial Engagement & Discovery
2. Phase 2: Value Demonstration & Stakeholder Alignment
3. Phase 3: Negotiation & Close

Include specific tactics for:
- Engaging decision makers and champions
- Neutralizing blockers
- Differentiating from competitors
- Mitigating identified risks
- Accelerating timeline to close

Remember to include: STRATEGY_EFFECTIVENESS_SCORE: <number>/100
"""

    def _extract_metrics(self, narrative: str) -> dict[str, int]:
        """Extract numeric metrics from strategy narrative"""
        metrics = {}

        # Primary metric: STRATEGY_EFFECTIVENESS_SCORE
        match = re.search(
            r"STRATEGY_EFFECTIVENESS_SCORE:\s*(\d+)(?:/100)?", narrative, re.IGNORECASE
        )
        if match:
            metrics["strategy_score"] = int(match.group(1))

        # Look for phase-specific scores if present
        phase_matches = re.findall(r"Phase\s+\d+.*?(\d+)%", narrative, re.IGNORECASE)
        if phase_matches:
            metrics["phase_confidence_avg"] = int(
                sum(int(m) for m in phase_matches) / len(phase_matches)
            )

        return metrics

    def _extract_strategic_phases(self, narrative: str) -> list[str]:
        """Extract key strategic phases and tactics"""
        findings = []

        # Look for phase headers
        phase_pattern = r"Phase\s+\d+:([^\n]+)"
        phases = re.findall(phase_pattern, narrative, re.IGNORECASE)

        for phase in phases[:3]:  # Limit to 3 phases
            findings.append(f"Strategic Phase: {phase.strip()}")

        # Look for key tactics
        tactic_indicators = [
            "key tactic",
            "critical action",
            "primary focus",
            "essential step",
            "priority",
        ]

        sentences = narrative.split(".")
        for sentence in sentences:
            sentence = sentence.strip()
            if any(indicator in sentence.lower() for indicator in tactic_indicators):
                if len(sentence) > 20 and len(sentence) < 150:
                    findings.append(sentence)
                    if len(findings) >= 5:  # Limit total findings
                        break

        return findings[:5]

    def _calculate_confidence(
        self, lead: LeadData, narrative: str, context: dict[str, Any]
    ) -> float:
        """Calculate confidence in strategy based on data richness and context"""
        # Input data completeness
        data_factors = [
            bool(lead.decision_makers),
            bool(lead.champions),
            bool(lead.timeline),
            bool(lead.competitors),
            lead.deal_size_expected is not None,
        ]
        data_completeness = sum(data_factors) / len(data_factors)

        # Context from previous stages
        has_context = bool(context.get("previous_stage_results"))
        context_score = 1.0 if has_context else 0.7

        # Strategy depth (narrative length and structure)
        has_phases = "Phase 1" in narrative and "Phase 2" in narrative
        has_score = "STRATEGY_EFFECTIVENESS_SCORE" in narrative.upper()
        narrative_length = len(narrative)

        depth_factors = [has_phases, has_score, narrative_length > 500]
        depth_score = sum(depth_factors) / len(depth_factors)

        # Combined confidence
        confidence = data_completeness * 0.4 + context_score * 0.3 + depth_score * 0.3

        return round(confidence, 2)
