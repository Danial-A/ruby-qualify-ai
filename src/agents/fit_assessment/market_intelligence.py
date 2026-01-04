import re
from typing import Any

from src.models import LeadData
from src.infrastructure.base_agent import NarrativeAgent
from src.schemas.results import NarrativeAgentResult
from src.protocols.agent import EvaluationStatus
from src.autogen_runtime import LLMClient, get_llm_client
from src.infrastructure.agent_config import load_agent_config


class MarketIntelligenceAgent(NarrativeAgent):
    """
    Analyzes market position, competitive landscape, and industry trends.

    Provides comprehensive market intelligence including growth dynamics,
    competitive intensity, and strategic positioning assessment.
    """

    def __init__(self, llm_client: LLMClient | None = None):
        # Load configuration from TOML
        self.config = load_agent_config(__file__, "market_intelligence.toml")

        super().__init__(agent_id=self.config.agent_id, agent_name=self.config.agent_name)
        self.llm_client = llm_client or get_llm_client()

    async def _evaluate_impl(self, lead: LeadData, context: dict[str, Any]) -> NarrativeAgentResult:
        """
        Generate market intelligence analysis using LLM.

        Args:
            lead: Lead data to evaluate
            context: Evaluation context

        Returns:
            NarrativeAgentResult with market analysis
        """
        try:
            # Get prompts from config
            system_prompt = self.config.system_prompt
            user_content = self._build_analysis_prompt(lead)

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
            key_findings = self._extract_key_findings(response)

            # Calculate confidence based on data richness
            confidence = self._calculate_confidence(lead, response)

            return NarrativeAgentResult(
                agent_id=self.agent_id_str,
                agent_name=self.agent_name_str,
                execution_time_ms=0.0,  # Set by base class
                status=EvaluationStatus.SUCCESS,
                narrative=response,
                extracted_metrics=extracted_metrics,
                key_findings=key_findings,
                confidence=confidence,
            )

        except Exception:
            # Let base class handle error result creation
            raise

    def _build_analysis_prompt(self, lead: LeadData) -> str:
        """Build structured prompt for market analysis"""
        competitors_str = ", ".join(lead.competitors) if lead.competitors else "None identified"
        growth_str = ", ".join(lead.growth_signals) if lead.growth_signals else "None provided"

        return f"""
Market Context:
- Company: {lead.company_name}
- Industry: {lead.industry}
- Company Size: {lead.company_size} employees
- Growth Signals: {growth_str}
- Known Competitors: {competitors_str}

Provide a comprehensive market intelligence analysis covering:
1. Industry growth trends and market dynamics
2. Competitive landscape assessment
3. Company's market positioning
4. Strategic timing and market readiness

Remember to include: MARKET_FIT_SCORE: <number>/100
"""

    def _extract_metrics(self, narrative: str) -> dict[str, int]:
        """
        Extract numeric metrics from narrative text.

        Looks for patterns like:
        - MARKET_FIT_SCORE: 82/100
        - MARKET_FIT_SCORE: 82
        """
        metrics = {}

        # Primary metric: MARKET_FIT_SCORE
        match = re.search(r"MARKET_FIT_SCORE:\s*(\d+)(?:/100)?", narrative, re.IGNORECASE)
        if match:
            metrics["market_fit_score"] = int(match.group(1))
        else:
            # Fallback: try to find any score pattern
            match = re.search(r"(?:score|rating):\s*(\d+)(?:/100)?", narrative, re.IGNORECASE)
            if match:
                metrics["market_fit_score"] = int(match.group(1))

        # Additional metrics if present
        growth_match = re.search(r"growth.*?(\d+)%", narrative, re.IGNORECASE)
        if growth_match:
            metrics["growth_rate"] = int(growth_match.group(1))

        return metrics

    def _extract_key_findings(self, narrative: str) -> list[str]:
        """
        Extract key findings from narrative.

        Looks for:
        - Sentences with strong indicators (strong, weak, favorable, etc.)
        - Bullet points or numbered lists
        - Summary statements
        """
        findings = []

        # Look for strong indicator phrases
        indicators = [
            "strong",
            "weak",
            "favorable",
            "unfavorable",
            "opportunity",
            "threat",
            "concern",
            "advantage",
            "key factor",
            "critical",
            "important",
        ]

        sentences = narrative.split(".")
        for sentence in sentences:
            sentence = sentence.strip()
            if any(indicator in sentence.lower() for indicator in indicators):
                if len(sentence) > 20 and len(sentence) < 200:  # Reasonable length
                    findings.append(sentence)

        # Limit to top 5 findings
        return findings[:5]

    def _calculate_confidence(self, lead: LeadData, narrative: str) -> float:
        """
        Calculate confidence based on data richness and analysis depth.

        Higher confidence when:
        - More input data available
        - Longer, more detailed analysis
        - Metrics successfully extracted
        """
        # Input data completeness
        data_fields = sum(
            [
                bool(lead.industry),
                bool(lead.company_size),
                bool(lead.growth_signals),
                bool(lead.competitors),
                lead.annual_revenue is not None,
            ]
        )
        data_completeness = data_fields / 5

        # Analysis depth (narrative length as proxy)
        min_length = 200
        max_length = 1000
        length = len(narrative)
        depth_score = min((length - min_length) / (max_length - min_length), 1.0)
        depth_score = max(depth_score, 0.0)

        # Metric extraction success
        has_score = "MARKET_FIT_SCORE" in narrative.upper()
        metric_score = 1.0 if has_score else 0.5

        # Combined confidence
        confidence = (data_completeness * 0.4) + (depth_score * 0.3) + (metric_score * 0.3)

        return round(confidence, 2)
