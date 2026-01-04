#!/usr/bin/env python3
"""
QualifyAI - Lead Qualification CLI

Simple command-line interface for running lead qualification assessments.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

from src.models import LeadData
from src.qualification_pipeline import create_default_pipeline
from src.infrastructure.logging_config import setup_logging
from src.protocols.agent import DecisionOutcome


# Available built-in scenarios
SCENARIOS = {
    "perfect_lead": "tests/data/leads/perfect_lead.json",
    "stage1_reject": "tests/data/leads/stage1_reject.json",
    "stage2_reject": "tests/data/leads/stage2_reject.json",
    "stage3_reject": "tests/data/leads/stage3_reject.json",
    "borderline_pass": "tests/data/leads/borderline_pass.json",
}


def print_header(text: str, char: str = "="):
    """Print a formatted header."""
    width = 80
    print(f"\n{char * width}")
    print(f"{text.center(width)}")
    print(f"{char * width}\n")


def print_summary_result(result, lead_name: str, verbose: bool = False):
    """Print a clean summary of the qualification result."""

    # Header
    print_header(f"QUALIFYAI RESULT: {lead_name}")

    # Final decision
    decision = result.final_decision
    decision_emoji = "✅" if decision == DecisionOutcome.QUALIFIED else "❌"

    print(f"{decision_emoji} FINAL DECISION: {decision.value.upper()}\n")

    # Stage-by-stage summary
    print("STAGE RESULTS:")
    print("-" * 80)

    for stage_result in result.stage_results:
        stage_name = stage_result.stage_name
        decision = stage_result.decision

        # Format decision with emoji
        if (
            decision.outcome == DecisionOutcome.PROCEED
            or decision.outcome == DecisionOutcome.QUALIFIED
        ):
            status_emoji = "✅"
            status_text = "PASS"
        else:
            status_emoji = "❌"
            status_text = "REJECT"

        # Get key metrics from aggregated_results
        metrics = stage_result.aggregated_results.metrics

        if "avg_score" in metrics:
            detail = f"(avg: {metrics['avg_score']:.0f}, min: {metrics.get('min_score', 0):.0f})"
        elif "risk_level" in metrics:
            detail = f"(risk: {metrics.get('risk_level', 'UNKNOWN')})"
        else:
            detail = ""

        print(f"{status_emoji} Stage: {stage_name:30s} {status_text:8s} {detail}")

        # Show reasoning preview from decision
        if stage_result.decision.reasoning:
            reasoning_preview = stage_result.decision.reasoning[:100]
            print(f"   └─ {reasoning_preview}...")

    print("-" * 80)

    # Summary explanation
    print("\nSUMMARY:")
    if result.final_decision == DecisionOutcome.QUALIFIED:
        print("  Lead QUALIFIED after passing all 3 stages.")
        print("  All evaluation criteria met successfully.")
    else:
        # Find which stage rejected
        for stage_result in result.stage_results:
            if stage_result.decision.outcome == DecisionOutcome.REJECT:
                print(f"  Lead REJECTED at {stage_result.stage_name}.")
                print(f"  Reason: {stage_result.decision.reasoning[:150]}")
                break

    # Execution stats
    total_time = result.total_execution_time_ms
    print(f"\n  Total execution time: {total_time:.0f}ms ({total_time/1000:.1f}s)")

    # Verbose mode: show agent details
    if verbose:
        print("\n" + "=" * 80)
        print("DETAILED AGENT RESULTS")
        print("=" * 80)

        for stage_result in result.stage_results:
            print(f"\n{stage_result.stage_name}:")
            print("-" * 80)

            for i, agent_result in enumerate(stage_result.aggregated_results.results, 1):
                # Access Pydantic model attributes directly
                agent_name = getattr(agent_result, "agent_name", "Unknown")
                status = getattr(agent_result, "status", "unknown")

                print(f"\n  Agent {i}: {agent_name}")
                print(f"    Status: {status}")

                # Show relevant metrics based on agent type
                if hasattr(agent_result, "score"):
                    score = agent_result.score
                    confidence = getattr(agent_result, "confidence", 0.0)
                    recommendation = getattr(agent_result, "recommendation", "N/A")
                    print(f"    Score: {score}/100 (confidence: {confidence:.0%})")
                    print(f"    Recommendation: {recommendation}")

                elif hasattr(agent_result, "risk_level"):
                    risk_level = agent_result.risk_level
                    risk_score = getattr(agent_result, "risk_score", 0)
                    print(f"    Risk Level: {risk_level}")
                    print(f"    Risk Score: {risk_score}/100")

                elif hasattr(agent_result, "resource_score"):
                    resource_score = agent_result.resource_score
                    print(f"    Resource Score: {resource_score}/100")

                # Show reasoning preview
                reasoning = getattr(agent_result, "reasoning", "")
                if reasoning:
                    preview = reasoning[:200] + "..." if len(reasoning) > 200 else reasoning
                    print(f"    Reasoning: {preview}")

                exec_time = getattr(agent_result, "execution_time_ms", 0)
                print(f"    Execution Time: {exec_time:.1f}ms")

    print("\n" + "=" * 80)

    # Helpful hints
    if not verbose:
        print("\nTo see detailed agent outputs, add --verbose flag")
    print("To save results as JSON, add --json-out <filename>")
    print()


async def run_qualification(
    lead_file: Path, verbose: bool = False, json_out: Optional[Path] = None
):
    """Run qualification on a single lead."""

    # Load lead data
    try:
        with open(lead_file, "r", encoding="utf-8") as f:
            lead_dict = json.load(f)
        lead = LeadData(**lead_dict)
    except FileNotFoundError:
        print(f"❌ Error: Lead file not found: {lead_file}")
        return False
    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON in lead file: {e}")
        return False
    except Exception as e:
        print(f"❌ Error loading lead: {e}")
        return False

    # Create pipeline
    pipeline = create_default_pipeline()

    # Run qualification
    try:
        result = await pipeline.qualify(lead)
    except Exception as e:
        print(f"❌ Error during qualification: {e}")
        import traceback

        traceback.print_exc()
        return False

    # Print results
    lead_name = lead_file.stem
    print_summary_result(result, lead_name, verbose=verbose)

    # Save JSON output if requested
    if json_out:
        try:
            with open(json_out, "w", encoding="utf-8") as f:
                json.dump(result.model_dump(), f, indent=2, default=str)
            print(f"✅ Results saved to: {json_out}")
        except Exception as e:
            print(f"⚠️  Warning: Could not save JSON output: {e}")

    return result.final_decision == DecisionOutcome.QUALIFIED


def main():
    """Main CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description="QualifyAI - Lead Qualification System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run a built-in scenario
  python -m src.app --scenario perfect_lead
  
  # Run your own lead file
  python -m src.app --lead-file path/to/my_lead.json
  
  # Show detailed agent outputs
  python -m src.app --scenario perfect_lead --verbose
  
  # Save results as JSON
  python -m src.app --lead-file my_lead.json --json-out result.json

Available scenarios:
  perfect_lead, stage1_reject, stage2_reject, stage3_reject, borderline_pass
        """,
    )

    # Input options (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--scenario", choices=list(SCENARIOS.keys()), help="Run a built-in test scenario"
    )
    input_group.add_argument("--lead-file", type=Path, help="Path to a custom lead JSON file")

    # Output options
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Show detailed agent-level results"
    )
    parser.add_argument("--json-out", type=Path, help="Save full results to JSON file")
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Set logging level (default: from LOG_LEVEL env var or WARNING)",
    )

    args = parser.parse_args()

    # Setup logging
    import os

    log_level = args.log_level or os.getenv("LOG_LEVEL", "WARNING")
    setup_logging(level=log_level)

    # Determine lead file
    if args.scenario:
        lead_file = Path(SCENARIOS[args.scenario])
    else:
        lead_file = args.lead_file

    # Run qualification
    try:
        success = asyncio.run(
            run_qualification(lead_file=lead_file, verbose=args.verbose, json_out=args.json_out)
        )
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
