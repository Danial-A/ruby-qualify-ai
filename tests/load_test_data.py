"""
Test Data Loader

Loads lead data from JSON files for testing the QualifyAI pipeline.
Supports both individual files and batch loading from directory.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.models import LeadData, Stakeholder


def load_lead_from_json(filepath: Path) -> LeadData:
    """
    Load a single lead from a JSON file.

    Args:
        filepath: Path to JSON file

    Returns:
        LeadData instance
    """
    with open(filepath, "r") as f:
        data = json.load(f)

    # Convert stakeholder dicts to Stakeholder objects
    decision_makers = [Stakeholder(**dm) for dm in data.get("decision_makers", [])]
    champions = [Stakeholder(**c) for c in data.get("champions", [])]
    blockers = [Stakeholder(**b) for b in data.get("blockers", [])]

    # Create LeadData instance
    return LeadData(
        company_name=data["company_name"],
        industry=data["industry"],
        company_size=data["company_size"],
        funding_stage=data["funding_stage"],
        annual_revenue=data["annual_revenue"],
        growth_signals=data.get("growth_signals", []),
        budget=data["budget"],
        deal_size_expected=data["deal_size_expected"],
        pricing_sensitivity=data["pricing_sensitivity"],
        tech_stack=data.get("tech_stack", []),
        integration_requirements=data.get("integration_requirements", []),
        compliance_requirements=data.get("compliance_requirements", []),
        primary_contact=data["primary_contact"],
        decision_makers=decision_makers,
        champions=champions,
        blockers=blockers,
        existing_vendor_relationships=data.get("existing_vendor_relationships", []),
        risks=data.get("risks", []),
        timeline=data["timeline"],
        resource_needs=data.get("resource_needs", []),
        competitors=data.get("competitors", []),
    )


def load_all_leads(directory: Optional[Path] = None) -> Dict[str, LeadData]:
    """
    Load all lead JSON files from a directory.

    Args:
        directory: Path to directory containing JSON files (defaults to tests/data/leads)

    Returns:
        Dictionary mapping lead names to LeadData instances
    """
    if directory is None:
        directory = Path(__file__).parent / "data" / "leads"

    directory = Path(directory)

    if not directory.exists():
        raise FileNotFoundError(f"Lead data directory not found: {directory}")

    leads = {}

    # Load all JSON files
    for json_file in sorted(directory.glob("*.json")):
        if json_file.name == "manifest.json":
            continue

        # Use filename without extension as key
        lead_name = json_file.stem

        try:
            leads[lead_name] = load_lead_from_json(json_file)
        except Exception as e:
            print(f"⚠️  Failed to load {json_file.name}: {e}")

    return leads


def load_manifest(directory: Optional[Path] = None) -> Dict:
    """
    Load the manifest file that describes all test leads.

    Args:
        directory: Path to directory containing manifest.json

    Returns:
        Manifest dictionary
    """
    if directory is None:
        directory = Path(__file__).parent / "data" / "leads"

    manifest_path = Path(directory) / "manifest.json"

    if not manifest_path.exists():
        return {}

    with open(manifest_path, "r") as f:
        return json.load(f)


def get_leads_by_scenario(scenario: str, directory: Optional[Path] = None) -> Dict[str, LeadData]:
    """
    Get all leads matching a specific scenario.

    Args:
        scenario: Scenario name (e.g., "perfect", "poor_fit", "high_risk")
        directory: Path to directory containing lead files

    Returns:
        Dictionary of matching leads
    """
    manifest = load_manifest(directory)
    all_leads = load_all_leads(directory)

    matching_leads = {}
    for lead_name, lead_info in manifest.items():
        if lead_info.get("scenario") == scenario:
            if lead_name in all_leads:
                matching_leads[lead_name] = all_leads[lead_name]

    return matching_leads


# Backward compatibility: Load original test leads
def load_legacy_test_leads() -> Dict[str, LeadData]:
    """
    Load the original 5 test leads for backward compatibility.

    Returns:
        Dictionary with original test lead names
    """
    directory = Path(__file__).parent / "data" / "leads"
    all_leads = load_all_leads(directory)

    # Map to original names
    legacy_mapping = {
        "perfect_lead": "perfect_lead",
        "stage1_reject": "stage1_reject",
        "stage2_reject": "stage2_reject",
        "stage3_reject": "stage3_reject",
        "borderline_pass": "borderline_pass",
    }

    legacy_leads = {}
    for old_name, new_name in legacy_mapping.items():
        if new_name in all_leads:
            legacy_leads[old_name] = all_leads[new_name]

    return legacy_leads


# Main export for backward compatibility
test_leads = load_legacy_test_leads()


if __name__ == "__main__":
    # Test the loader
    print("📂 Loading test leads from JSON files...\n")

    leads = load_all_leads()
    print(f"✅ Loaded {len(leads)} leads:\n")

    for name, lead in leads.items():
        print(f"  • {name}: {lead.company_name} ({lead.industry})")

    # Load manifest
    manifest = load_manifest()
    if manifest:
        print(f"\n📋 Manifest contains {len(manifest)} entries")

        # Show scenario breakdown
        scenarios = {}
        for lead_info in manifest.values():
            scenario = lead_info.get("scenario", "unknown")
            scenarios[scenario] = scenarios.get(scenario, 0) + 1

        print("\n📊 Scenario breakdown:")
        for scenario, count in sorted(scenarios.items()):
            print(f"  • {scenario}: {count} leads")
