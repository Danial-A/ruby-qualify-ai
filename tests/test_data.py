"""
Test Data Module

This module now loads test leads from JSON files instead of hardcoding them.
The JSON files are located in tests/data/leads/ and can be generated using
scripts/generate_synthetic_leads.py

For backward compatibility, the original test lead names are preserved.
"""

from tests.load_test_data import (
    load_all_leads,
    load_legacy_test_leads,
    load_manifest,
    get_leads_by_scenario,
)

# Load all test leads from JSON files
test_leads = load_legacy_test_leads()

# Also expose individual leads for backward compatibility
perfect_lead = test_leads.get("perfect_lead")
stage1_reject = test_leads.get("stage1_reject")
stage2_reject = test_leads.get("stage2_reject")
stage3_reject = test_leads.get("stage3_reject")
borderline_pass = test_leads.get("borderline_pass")

# Expose loader functions for advanced usage
__all__ = [
    "test_leads",
    "perfect_lead",
    "stage1_reject",
    "stage2_reject",
    "stage3_reject",
    "borderline_pass",
    "load_all_leads",
    "load_manifest",
    "get_leads_by_scenario",
]
