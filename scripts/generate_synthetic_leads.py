"""
Synthetic Lead Data Generator

Generates diverse, realistic lead data for testing the QualifyAI pipeline.
Creates leads across different industries, company sizes, and scenarios.
"""
import json
import random
from pathlib import Path
from typing import List, Dict, Any


# Configuration data pools
INDUSTRIES = [
    "Enterprise SaaS", "Financial Services", "Healthcare", "E-commerce",
    "Technology", "Manufacturing", "Retail", "Education", "Media",
    "Telecommunications", "Insurance", "Real Estate", "Logistics",
    "Cybersecurity", "DevOps", "Data Analytics", "AI/ML"
]

FUNDING_STAGES = [
    "Pre-seed", "Seed", "Series A", "Series B", "Series C", "Series D",
    "Growth", "Public", "Bootstrapped", "Private Equity"
]

TECH_STACKS = {
    "modern": [
        "AWS (EC2, S3, Lambda, RDS, EKS)", "Azure (AKS, Cosmos DB, Functions)", 
        "Kubernetes 1.28", "Docker", "Python 3.11 (Django, FastAPI)", "Node.js 20 (Express, NestJS)",
        "React 18", "TypeScript 5.0", "PostgreSQL 15", "Redis 7", "Elasticsearch 8",
        "Kafka", "GraphQL", "Go 1.21", "Terraform", "GitHub Actions", "Datadog"
    ],
    "enterprise": [
        "Azure Cloud Services", "Java 17 (Spring Boot 3.x)", ".NET 8", "C#",
        "Oracle Database 19c", "SQL Server 2022", "SAP HANA", "Angular 17",
        "VMware vSphere 8", "IBM WebSphere", "Red Hat OpenShift 4.14", "Jenkins",
        "Splunk Enterprise", "ServiceNow", "Salesforce Enterprise"
    ],
    "legacy": [
        "On-premise data centers (3 locations)", "COBOL on IBM z/OS", 
        "Mainframe systems (40+ years old)", "Oracle 11g (end of life)",
        "Perl 5", "VB.NET", "Windows Server 2012 (unsupported)",
        "Custom proprietary systems", "FTP-based integrations", "SOAP APIs",
        "Legacy AS/400 systems"
    ],
    "startup": [
        "Vercel", "Next.js 14", "Supabase", "Tailwind CSS 3", "Prisma ORM",
        "MongoDB Atlas", "Firebase", "Stripe", "Auth0", "SendGrid",
        "Cloudflare Workers", "Railway", "PlanetScale", "Render"
    ]
}

INTEGRATIONS = [
    "Salesforce CRM (Enterprise Edition, 500+ users)",
    "Slack (Enterprise Grid, 2,000+ users)",
    "Microsoft Teams (E5 licenses)",
    "Jira Software (Premium, 300+ projects)",
    "Confluence (Enterprise, 1,000+ spaces)",
    "GitHub Enterprise (500+ repos, SAML SSO)",
    "GitLab Ultimate (self-hosted, 200+ projects)",
    "Zendesk Support (Enterprise, 50 agents)",
    "Intercom (Advanced plan)",
    "HubSpot (Marketing Hub Enterprise)",
    "Marketo Engage (Ultimate package)",
    "Google Workspace (Enterprise, 1,000+ users)",
    "Office 365 (E5, 2,000+ licenses)",
    "SAP ERP (S/4HANA)",
    "Oracle EBS (12.2)",
    "Workday HCM (Enterprise)",
    "ServiceNow ITSM (Enterprise)",
    "Datadog (Pro plan, 500+ hosts)",
    "New Relic (Enterprise, full stack)",
    "PagerDuty (Business plan, 50+ users)",
    "Snowflake (Enterprise, 10TB+ data)",
    "Tableau (Enterprise, 200+ users)",
    "Looker (Enterprise)",
    "Segment (Business Tier)",
    "Amplitude (Enterprise, 10M+ events/month)"
]

COMPLIANCE = [
    "SOC 2 Type II (annual audit, last completed Q4 2025)",
    "GDPR (EU data residency requirements, DPO appointed)",
    "HIPAA (BAA required, PHI handling procedures)",
    "PCI-DSS Level 1 (quarterly scans, annual audit)",
    "ISO 27001:2022 (certified, annual surveillance audit)",
    "CCPA (California consumer data rights, opt-out procedures)",
    "FINRA (financial services regulations, audit trail requirements)",
    "FedRAMP Moderate (government cloud authorization)",
    "NIST 800-53 (security controls framework)",
    "FISMA (federal information security requirements)",
    "HITRUST CSF (healthcare security framework)",
    "SOX (Sarbanes-Oxley, financial controls)",
    "GLBA (Gramm-Leach-Bliley, financial privacy)"
]

ROLES = [
    "CTO", "VP Engineering", "Director of Engineering", "VP Operations",
    "CEO", "CFO", "VP Product", "Head of DevOps", "Platform Engineering Director",
    "Engineering Manager", "Senior Engineer", "Tech Lead", "Security Director",
    "VP IT", "Chief Architect"
]

GROWTH_SIGNALS = [
    "Hiring 50+ engineers in next 6 months (15 open reqs currently)",
    "Recent $50M Series B funding round led by top-tier VC",
    "Expanding from SMB to enterprise market segment with dedicated team",
    "New product line launching Q2 2026 targeting Fortune 500 customers",
    "Revenue growth 150% YoY for past 3 years, on track for $100M ARR",
    "IPO preparation underway, targeting Q4 2026 listing on NASDAQ",
    "Acquired 3 competitors in past 18 months, integrating technology stacks",
    "Strategic partnership announced with Microsoft/AWS/Google Cloud",
    "Opened new offices in London, Singapore, Sydney with 200+ employees",
    "Won 'Best Enterprise Software' award at major industry conference",
    "Featured in TechCrunch, Forbes, and WSJ in past quarter",
    "Customer base grew from 500 to 5,000 enterprise customers in 12 months",
    "Migrating entire infrastructure to cloud (AWS/Azure) - $10M investment",
    "Building out new data science and ML team (20 PhD-level hires)",
    "Expanding into 3 new verticals (healthcare, finance, retail) with $50M investment"
]

RISKS = [
    "Budget freeze announced for Q4 2026 pending board review of all capital expenditures",
    "Pending merger with competitor expected to close in 6 months, integration uncertainty",
    "CEO announced departure effective Q2, replacement search underway with board",
    "Company-wide restructuring affecting 15% of workforce across all departments",
    "Layoffs announced: 200 employees across engineering and sales organizations",
    "Failed previous implementation with competitor product 18 months ago, team skeptical",
    "Existing 3-year contract with incumbent vendor expires in 8 months, renewal under discussion",
    "Security audit revealed compliance gaps requiring immediate remediation",
    "Recent data breach affecting 10,000 customers, regulatory investigation ongoing",
    "CFO pushing for 20% cost reduction initiatives across all departments",
    "Significant technical debt from legacy systems making integration complex and risky",
    "Key champion (VP Engineering) may leave for competitor, succession planning unclear",
    "Board of directors skeptical of new technology investments after failed projects",
    "Competitive pressure from well-funded startup with similar solution at lower price",
    "Regulatory changes (GDPR, CCPA) requiring $2M compliance investment",
    "Recent failed migration project created organizational change fatigue",
    "Limited internal technical resources (only 2 DevOps engineers for 50-person team)",
    "Procurement process requires 6+ months with 5 approval layers and legal review",
    "Tight timeline: must go live before fiscal year end (3 months) for budget recognition",
    "Previous vendor relationship ended poorly with litigation, creating trust issues"
]

COMPETITORS = [
    "CircleCI (currently evaluating, 30-day pilot in progress with platform team)",
    "GitHub Actions (used by 30% of teams already, strong internal support)",
    "Jenkins (legacy system with 500+ pipelines, looking to replace)",
    "GitLab CI/CD (strong advocate in VP Engineering, integrated with GitLab SCM)",
    "Azure DevOps (preferred by IT due to Microsoft partnership, EA discount)",
    "Travis CI (existing contract expires Q3 2026, up for renewal)",
    "TeamCity (JetBrains, used by Java teams, 50 build configurations)",
    "Bamboo (Atlassian ecosystem, integrated with Jira, 100+ plans)",
    "Buildkite (preferred by platform team, hybrid architecture)",
    "Drone CI (open source option under consideration, cost-sensitive)"
]

FIRST_NAMES = [
    "Sarah", "David", "Michael", "Jennifer", "Robert", "Lisa", "James",
    "Maria", "John", "Emily", "William", "Jessica", "Alex", "Rachel",
    "Tom", "Amanda", "Kevin", "Michelle", "Brian", "Lauren"
]

LAST_NAMES = [
    "Chen", "Park", "Smith", "Johnson", "Williams", "Garcia", "Martinez",
    "Rodriguez", "Lee", "Kim", "Patel", "Singh", "Liu", "Wang", "Brown",
    "Davis", "Miller", "Wilson", "Moore", "Taylor"
]


def generate_name() -> str:
    """Generate a random full name"""
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


def generate_company_name(industry: str) -> str:
    """Generate a company name based on industry"""
    prefixes = ["Tech", "Digital", "Cloud", "Smart", "Next", "Quantum", "Apex", "Prime", "Global", "Innovative"]
    suffixes = ["Corp", "Inc", "Solutions", "Systems", "Technologies", "Labs", "Ventures", "Group", "Enterprises"]
    
    if random.random() < 0.3:
        # Industry-specific name
        industry_words = industry.split()
        return f"{random.choice(industry_words)} {random.choice(suffixes)}"
    else:
        return f"{random.choice(prefixes)}{random.choice(suffixes)}"


def generate_stakeholder(role: str = None, influence_range: tuple = (6, 10), add_notes: bool = True) -> Dict[str, Any]:
    """Generate a stakeholder with detailed notes"""
    name = generate_name()
    selected_role = role or random.choice(ROLES)
    influence = random.randint(*influence_range)
    
    stakeholder = {
        "name": name,
        "role": selected_role,
        "influence_level": influence
    }
    
    if add_notes:
        # Generate detailed notes about the stakeholder
        tenure = random.randint(1, 8)
        backgrounds = [
            f"Previously at Google/Amazon/Microsoft for {random.randint(3,10)} years",
            f"Former startup CTO with 2 successful exits, values innovation",
            f"Traditional enterprise background, process-oriented, risk-averse",
            f"Strong technical background, still writes code regularly",
            f"Business-focused MBA, prioritizes metrics and ROI over technology",
            f"Internal promotion after {tenure} years, deep company knowledge",
            f"External hire 6 months ago, bringing fresh perspective"
        ]
        
        work_styles = [
            "Responds quickly to emails, prefers async communication",
            "Prefers in-person meetings, relationship-driven decision maker",
            "Data-driven, requires extensive proof and case studies",
            "Trusts team recommendations, delegates technical decisions",
            "Hands-on evaluator, wants to test product personally"
        ]
        
        notes = f"Tenure: {tenure} years. {random.choice(backgrounds)}. {random.choice(work_styles)}."
        stakeholder["notes"] = notes
    
    return stakeholder


def generate_lead(scenario: str = "random") -> Dict[str, Any]:
    """
    Generate a synthetic lead based on scenario.
    
    Scenarios:
    - perfect: Ideal lead that should qualify
    - poor_fit: Bad ICP fit (stage 1 reject)
    - low_win_prob: Poor win probability (stage 2 reject)
    - high_risk: Too risky (stage 3 reject)
    - borderline: Just meets thresholds
    - random: Random characteristics
    """
    
    # Base attributes
    industry = random.choice(INDUSTRIES)
    funding_stage = random.choice(FUNDING_STAGES)
    
    if scenario == "perfect":
        company_size = random.randint(200, 2000)
        annual_revenue = random.randint(20_000_000, 200_000_000)
        budget = random.randint(300_000, 1_000_000)
        deal_size = int(budget * random.uniform(0.5, 0.8))
        tech_stack = random.sample(TECH_STACKS["modern"], k=random.randint(8, 12))
        integrations = random.sample(INTEGRATIONS, k=random.randint(8, 15))
        compliance = random.sample(COMPLIANCE, k=random.randint(3, 6))
        growth_signals = random.sample(GROWTH_SIGNALS, k=random.randint(5, 10))
        pricing_sensitivity = random.choice(["low", "medium"])
        num_decision_makers = random.randint(3, 5)
        num_champions = random.randint(2, 4)
        num_blockers = 0
        risks = random.sample(RISKS, k=random.randint(2, 4))
        competitors_list = random.sample(COMPETITORS, k=random.randint(2, 5))
        
    elif scenario == "poor_fit":
        company_size = random.randint(5, 50)
        annual_revenue = random.randint(50_000, 1_000_000)
        budget = random.randint(1_000, 20_000)
        deal_size = budget * random.randint(2, 10)
        tech_stack = random.sample(TECH_STACKS["legacy"] + TECH_STACKS["startup"], k=random.randint(3, 7))
        integrations = random.sample(INTEGRATIONS, k=random.randint(1, 4))
        compliance = random.sample(COMPLIANCE, k=random.randint(0, 2))
        growth_signals = random.sample(GROWTH_SIGNALS, k=random.randint(0, 2))
        pricing_sensitivity = "high"
        num_decision_makers = random.randint(1, 2)
        num_champions = 0
        num_blockers = random.randint(0, 2)
        risks = random.sample(RISKS, k=random.randint(3, 6))
        competitors_list = random.sample(COMPETITORS, k=random.randint(0, 2))
        
    elif scenario == "low_win_prob":
        company_size = random.randint(1000, 5000)
        annual_revenue = random.randint(100_000_000, 1_000_000_000)
        budget = random.randint(500_000, 2_000_000)
        deal_size = int(budget * random.uniform(0.6, 0.9))
        tech_stack = random.sample(TECH_STACKS["legacy"] + TECH_STACKS["enterprise"], k=random.randint(3, 5))
        growth_signals = random.sample(GROWTH_SIGNALS, k=random.randint(1, 2))
        pricing_sensitivity = "medium"
        num_decision_makers = random.randint(1, 2)
        num_champions = 0
        num_blockers = random.randint(2, 4)
        risks = random.sample(RISKS, k=random.randint(2, 3))
        
    elif scenario == "high_risk":
        company_size = random.randint(300, 1500)
        annual_revenue = random.randint(30_000_000, 150_000_000)
        budget = random.randint(200_000, 800_000)
        deal_size = int(budget * random.uniform(0.5, 0.8))
        tech_stack = random.sample(TECH_STACKS["modern"], k=random.randint(3, 5))
        growth_signals = random.sample(GROWTH_SIGNALS, k=random.randint(2, 4))
        pricing_sensitivity = "medium"
        num_decision_makers = random.randint(1, 2)
        num_champions = random.randint(1, 2)
        num_blockers = random.randint(0, 1)
        risks = random.sample(RISKS, k=random.randint(4, 6))
        
    elif scenario == "borderline":
        company_size = random.randint(150, 400)
        annual_revenue = random.randint(10_000_000, 30_000_000)
        budget = random.randint(150_000, 300_000)
        deal_size = int(budget * random.uniform(0.7, 0.95))
        tech_stack = random.sample(TECH_STACKS["modern"] + TECH_STACKS["enterprise"], k=random.randint(3, 4))
        growth_signals = random.sample(GROWTH_SIGNALS, k=random.randint(1, 3))
        pricing_sensitivity = "medium"
        num_decision_makers = random.randint(1, 2)
        num_champions = 1
        num_blockers = random.randint(0, 1)
        risks = random.sample(RISKS, k=random.randint(2, 3))
        
    else:  # random
        company_size = random.randint(10, 5000)
        annual_revenue = random.randint(100_000, 500_000_000)
        budget = random.randint(5_000, 2_000_000)
        deal_size = int(budget * random.uniform(0.3, 1.5))
        
        # Mix tech stacks
        all_tech = TECH_STACKS["modern"] + TECH_STACKS["enterprise"] + TECH_STACKS["startup"]
        tech_stack = random.sample(all_tech, k=random.randint(2, 6))
        growth_signals = random.sample(GROWTH_SIGNALS, k=random.randint(0, 4))
        pricing_sensitivity = random.choice(["low", "medium", "high"])
        num_decision_makers = random.randint(1, 3)
        num_champions = random.randint(0, 2)
        num_blockers = random.randint(0, 3)
        risks = random.sample(RISKS, k=random.randint(0, 5))
    
    # Generate stakeholders
    decision_makers = [generate_stakeholder(influence_range=(7, 10)) for _ in range(num_decision_makers)]
    champions = [generate_stakeholder(influence_range=(6, 9)) for _ in range(num_champions)]
    blockers = [generate_stakeholder(influence_range=(6, 9)) for _ in range(num_blockers)]
    
    # Generate other attributes
    integrations = random.sample(INTEGRATIONS, k=random.randint(0, 5))
    compliance = random.sample(COMPLIANCE, k=random.randint(0, 3))
    vendors = random.sample(["GitHub", "GitLab", "Atlassian", "Microsoft", "Google", "AWS", "Salesforce"], k=random.randint(0, 3))
    competitors_list = random.sample(COMPETITORS, k=random.randint(0, 4))
    
    timelines = ["Immediate", "Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026", "6-12 months", "12-18 months"]
    resource_needs_options = [
        "Solutions Engineer for POC", "Standard implementation", "24/7 support",
        "Dedicated account team", "Custom integrations", "Training sessions",
        "Migration support", "Security review", "Compliance audit"
    ]
    
    return {
        "company_name": generate_company_name(industry),
        "industry": industry,
        "company_size": company_size,
        "funding_stage": funding_stage,
        "annual_revenue": annual_revenue,
        "growth_signals": growth_signals,
        "budget": budget,
        "deal_size_expected": deal_size,
        "pricing_sensitivity": pricing_sensitivity,
        "tech_stack": tech_stack,
        "integration_requirements": integrations,
        "compliance_requirements": compliance,
        "primary_contact": decision_makers[0]["name"] if decision_makers else generate_name(),
        "decision_makers": decision_makers,
        "champions": champions,
        "blockers": blockers,
        "existing_vendor_relationships": vendors,
        "risks": risks,
        "timeline": random.choice(timelines),
        "resource_needs": random.sample(resource_needs_options, k=random.randint(1, 3)),
        "competitors": competitors_list
    }


def generate_dataset(output_dir: Path, num_leads: int = 20):
    """Generate a dataset of synthetic leads"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate leads by scenario
    scenarios = {
        "perfect": 5,
        "poor_fit": 3,
        "low_win_prob": 3,
        "high_risk": 3,
        "borderline": 3,
        "random": num_leads - 17  # Fill the rest with random
    }
    
    lead_count = 0
    manifest = {}
    
    for scenario, count in scenarios.items():
        for i in range(count):
            lead_count += 1
            lead_data = generate_lead(scenario)
            
            # Create filename
            filename = f"synthetic_{scenario}_{i+1:02d}.json"
            filepath = output_dir / filename
            
            # Save to file
            with open(filepath, 'w') as f:
                json.dump(lead_data, f, indent=2)
            
            # Add to manifest
            manifest[filename.replace('.json', '')] = {
                "file": filename,
                "scenario": scenario,
                "company": lead_data["company_name"],
                "industry": lead_data["industry"],
                "expected_outcome": get_expected_outcome(scenario)
            }
            
            print(f"✓ Generated {filename} - {lead_data['company_name']} ({scenario})")
    
    # Save manifest
    manifest_path = output_dir / "manifest.json"
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print(f"\n✅ Generated {lead_count} synthetic leads")
    print(f"📁 Saved to: {output_dir}")
    print(f"📋 Manifest: {manifest_path}")


def get_expected_outcome(scenario: str) -> str:
    """Get expected pipeline outcome for scenario"""
    outcomes = {
        "perfect": "QUALIFIED",
        "poor_fit": "REJECT (Stage 1)",
        "low_win_prob": "REJECT (Stage 2)",
        "high_risk": "REJECT (Stage 3)",
        "borderline": "QUALIFIED or REJECT (borderline)",
        "random": "VARIES"
    }
    return outcomes.get(scenario, "UNKNOWN")


if __name__ == "__main__":
    import sys
    
    # Get number of leads from command line or use default
    num_leads = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    
    output_dir = Path(__file__).parent.parent / "tests" / "data" / "leads"
    
    print(f"🔄 Generating {num_leads} synthetic leads...")
    print(f"📂 Output directory: {output_dir}\n")
    
    generate_dataset(output_dir, num_leads)
