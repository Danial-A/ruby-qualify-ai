# QualifyAI Agent Design

## 1. Purpose & Scope

This document defines the **domain-level design** for the 9 agents used in the QualifyAI 3-stage lead qualification pipeline.

- It specifies, for each agent:
  - Role and responsibilities
  - Inputs expected from `lead_data`
  - Output schema (fields and types)
  - Prompt and behavior guidelines
  - How its output participates in stage decision rules
- It is **implementation-agnostic**: it does not dictate how AutoGen Core, OpenAI, or any infrastructure is wired, only what each agent must do from the pipeline’s perspective.

The primary goal is to make implementation of each agent **mechanical** and **testable**, and to keep decision rules independent of LLM vendor details.

---

## 2. Shared Data & Conventions

### 2.1 `LeadData` (conceptual)

`lead_data` is a `dict` (or Pydantic model) with, at minimum, the following conceptual fields. Implementations may group or extend these fields, but agents assume they can access this information.

- **Company & Market**
  - `company_name: str`
  - `industry: str`
  - `company_size: int` (employee count)
  - `funding_stage: str` (e.g. Seed, Series A, Series B, Public)
  - `annual_revenue: Optional[float]`
  - `growth_signals: Optional[list[str]]` (e.g. "hiring rapidly", "expanding to enterprise")

- **Budget & Deal Context**
  - `budget: Optional[float]` (estimated or stated budget for this initiative)
  - `deal_size_expected: Optional[float]`
  - `pricing_sensitivity: Optional[str]` (e.g. "high", "medium", "low")

- **Technical Context**
  - `tech_stack: list[str]` (e.g. ["AWS", "Kubernetes", "Python"])
  - `integration_requirements: Optional[list[str]]`
  - `compliance_requirements: Optional[list[str]]`

- **Stakeholders & Org Dynamics**
  - `primary_contact: Optional[str]`
  - `decision_makers: list[dict]` (e.g. `{ "name": "Sarah Chen", "role": "VP Engineering" }`)
  - `champions: Optional[list[dict]]`
  - `blockers: Optional[list[dict]]`
  - `existing_vendor_relationships: Optional[list[str]]`

- **Risks & Resources**
  - `risks: Optional[list[str]]` (budget freeze, merger, executive turnover, etc.)
  - `timeline: Optional[str]` (e.g. "Q2 2026", "immediate")
  - `resource_needs: Optional[list[str]]` (e.g. "24/7 support", "custom integrations")

Agents should not hard-fail if some fields are missing; instead, they should:

- Call out missing critical fields in `reasoning`.
- Adjust their `score` or `risk_level` conservatively.

### 2.2 Output Conventions

Unless explicitly stated otherwise, scoring agents follow these conventions:

- **Score range**: `0`–`100` (integer).
- **Recommendation**: one of `"PROCEED"` or `"REJECT"`.
- **Risk levels**: one of `"LOW"`, `"MEDIUM"`, `"HIGH"`.

All agents must produce outputs that can be validated by Pydantic models and used in pure decision rule functions.

---

## 3. Agent Overview

| Stage | Agent Name               | Uses Real LLM? | Output Type                             |
|-------|--------------------------|----------------|------------------------------------------|
| 1     | ICP Agent                | Optional/Hybrid| JSON `{ score, reasoning, recommendation }` |
| 1     | Budget Agent             | Rule-based/Hybrid | JSON `{ score, reasoning, recommendation }` |
| 1     | Market Intelligence Agent| **Real LLM**   | Narrative text with `MARKET_FIT_SCORE`   |
| 2     | Competition Agent        | Rule-based     | JSON `{ score, reasoning, recommendation }` |
| 2     | Stakeholder Agent        | **Real LLM**   | Narrative text with `CHAMPION_STRENGTH_SCORE` and other markers |
| 2     | Technical Fit Agent      | Rule-based/Hybrid | JSON `{ score, reasoning, recommendation }` |
| 3     | Risk Agent               | Rule-based/Hybrid | JSON `{ risk_level, concerns[], reasoning }` |
| 3     | Resource Agent           | Rule-based     | JSON `{ score, resource_requirements[], reasoning }` |
| 3     | Strategy Agent           | **Real LLM**   | Narrative playbook with `STRATEGY_EFFECTIVENESS_SCORE` |

Minimum requirement from the assignment: **at least 3 agents using real LLM calls (one per stage)**. This design assumes:

- Stage 1: Market Intelligence Agent (LLM)
- Stage 2: Stakeholder Agent (LLM)
- Stage 3: Strategy Agent (LLM)

Others can be implemented as rule-based, LLM-backed, or hybrid as time permits.

---

## 4. Stage 1 – Fit Assessment

**Stage Question:** Is this lead a good fit for our product?

### 4.1 ICP Agent

**Role**  
Evaluate whether the company matches the ideal customer profile based on size, industry, growth stage, and general business profile.

**Inputs from `lead_data`**
- `company_name`
- `industry`
- `company_size`
- `funding_stage`
- `annual_revenue` (optional)
- `growth_signals` (optional)

**Output schema**
```json
{
  "score": 0,
  "reasoning": "string",
  "recommendation": "PROCEED"
}
```

- `score`: ICP fit score (0–100).
- `reasoning`: short explanation of how the score was derived.
- `recommendation`: `"PROCEED"` if score ≥ 70, else `"REJECT"` (agent-level suggestion; stage may still override based on stage-wide rule).

**Prompt / behavior guidelines**
- System prompt: describe the ICP for the product (SaaS, company size range, industries, etc.).
- User content: provide a concise summary of the lead (company, industry, size, funding, etc.) from `lead_data`.
- Instruct the model (if using LLM) or logic (if rule-based) to:
  - Score fit on 0–100.
  - Explain major positive/negative factors.
  - Produce JSON strictly in the schema above.

---

### 4.2 Budget Agent

**Role**  
Assess whether the lead has sufficient budget and financial capacity to realistically purchase and implement the product at the expected deal size.

**Inputs from `lead_data`**
- `budget`
- `deal_size_expected`
- `funding_stage`
- `annual_revenue` (optional)
- Any additional budget-related fields (e.g. `pricing_sensitivity`).

**Output schema**
```json
{
  "score": 0,
  "reasoning": "string",
  "recommendation": "REJECT"
}
```

- `score`: Budget fit score (0–100).
- `reasoning`: description of budget sufficiency, constraints, and assumptions.
- `recommendation`: `"PROCEED"` if budget and financial signals seem adequate; `"REJECT"` otherwise.

**Prompt / behavior guidelines**
- Rule-based baseline can:
  - Compare `budget` against `deal_size_expected`.
  - Penalize very early funding stages with tiny budgets.
- If using LLM:
  - Ask the model to interpret ambiguous budget signals (e.g. “$500k yearly tooling budget”, “severe cost cutting”) and map them to a 0–100 budget score.
  - Require strict JSON output.

---

### 4.3 Market Intelligence Agent (LLM)

**Role**  
Analyze market position, competitive landscape, and industry trends to assess overall market fit.

**Inputs from `lead_data`**
- `industry`
- `company_size`
- `growth_signals`
- `competitors`
- Any additional market or region information if available.

**Output format**
- Multi-paragraph narrative with an embedded numeric score marker, for example:

```text
After analyzing the market landscape, I've identified several key factors.

The prospect operates in Enterprise SaaS, experiencing 23% YoY growth per...

MARKET_FIT_SCORE: 82/100

Competitive positioning shows they're a mid-market player expanding into...
...
Overall assessment: STRONG FIT.
```

Required elements:
- `MARKET_FIT_SCORE: <int>/100` line, where `<int>` is 0–100.
- Discussion of:
  - Market growth / contraction.
  - Competitive intensity.
  - Positioning of the prospect relative to competitors.

**Derived structured view (for internal parsing)**

Internally, the stage logic will parse the narrative into:

```json
{
  "market_fit_score": 0,
  "report": "full narrative text"
}
```

**Prompt / behavior guidelines**
- System prompt: instruct the model to act as a market intelligence analyst.
- User content: supply summarized context (industry, size, growth, competitors, etc.).
- Enforce inclusion of `MARKET_FIT_SCORE: <number>/100` exactly once.
- Encourage concise but insightful commentary (2–4 paragraphs).

---

## 5. Stage 2 – Win Probability Assessment

**Stage Question:** Can we win this deal?

### 5.1 Competition Agent

**Role**  
Evaluate the competitive landscape inside the specific deal and our relative positioning against named competitors.

**Inputs from `lead_data`**
- `competitors`
- `existing_vendor_relationships`
- Any signals about incumbents or preferred vendors.

**Output schema**
```json
{
  "score": 0,
  "reasoning": "string",
  "recommendation": "PROCEED"
}
```

- `score`: Competitive win likelihood from a competition-only perspective (0–100).
- `reasoning`: explanation including competitor strengths/weaknesses and how we compare.
- `recommendation`: `"PROCEED"` if competition seems manageable; `"REJECT"` if we are materially disadvantaged.

**Prompt / behavior guidelines**
- If LLM-backed, provide:
  - Brief description of the product and its differentiators.
  - List of known competitors and relationships.
  - Ask for a competitive win probability score and rationale.
- If rule-based, heuristics might:
  - Penalize many entrenched competitors.
  - Reward greenfield or weak incumbent situations.

---

### 5.2 Stakeholder Agent (LLM)

**Role**  
Map decision-makers, champions, blockers, and overall political landscape to determine stakeholder strength and influence.

**Inputs from `lead_data`**
- `decision_makers`
- `champions`
- `blockers`
- `primary_contact`
- `existing_vendor_relationships`

**Output format**
- Narrative stakeholder map including a numeric `CHAMPION_STRENGTH_SCORE` marker, e.g.:

```text
Stakeholder mapping reveals the following key players:

PRIMARY DECISION MAKER: Sarah Chen, VP Engineering (5yr tenure)
- INFLUENCE_LEVEL: 9/10
- CHAMPION_POTENTIAL: Strong

CHAMPION_STRENGTH_SCORE: 73/100

Key lieutenants: ...
BLOCKER: Tom Richards, VP Finance ...
Political landscape: MODERATELY FAVORABLE.
```

Required markers:
- `CHAMPION_STRENGTH_SCORE: <int>/100`.
- Descriptions of decision-maker(s), champion(s), blocker(s) and their influence.

**Derived structured view (for internal parsing)**

```json
{
  "champion_strength_score": 0,
  "narrative": "full stakeholder analysis",
  "has_strong_champion": true
}
```

**Prompt / behavior guidelines**
- System prompt: instruct the model to behave as an enterprise sales strategist.
- User content: provide structured stakeholder info derived from `lead_data`.
- Require explicit mapping of roles, influence, and an overall champion strength score.

---

### 5.3 Technical Fit Agent

**Role**  
Assess technical compatibility, integration complexity, and risk from a technology perspective.

**Inputs from `lead_data`**
- `tech_stack`
- `integration_requirements`
- `compliance_requirements`

**Output schema**
```json
{
  "score": 0,
  "reasoning": "string",
  "recommendation": "PROCEED"
}
```

- `score`: Technical fit score (0–100).
- `reasoning`: explanation of stack alignment, complexity, and any major blockers.
- `recommendation`: `"PROCEED"` if integration appears feasible and aligned; `"REJECT"` otherwise.

**Prompt / behavior guidelines**
- If rule-based, you can:
  - Reward matching cloud and language stacks.
  - Penalize legacy/mainframe-only environments.
- If LLM-backed, provide our reference architecture and the prospect’s stack; ask for a 0–100 compatibility score and explanation.

---

## 6. Stage 3 – Strategy & Execution Assessment

**Stage Question:** Do we have a clear path to close?

### 6.1 Risk Agent

**Role**  
Identify key deal risks and categorize the overall risk level.

**Inputs from `lead_data`**
- `risks`
- `timeline`
- Any signals about internal changes (e.g. mergers, re-orgs, budget freezes).

**Output schema**
```json
{
  "risk_level": "MEDIUM",
  "concerns": ["string"],
  "reasoning": "string"
}
```

- `risk_level`: one of `"LOW"`, `"MEDIUM"`, `"HIGH"`.
- `concerns`: list of key risk factors.
- `reasoning`: narrative justification for the chosen `risk_level`.

**Prompt / behavior guidelines**
- If LLM-assisted, prompt to:
  - Read all provided risk-related signals.
  - Classify them into LOW/MEDIUM/HIGH.
  - Ensure the rationale explicitly references input signals.
- If rule-based, define a simple heuristic:
  - Certain flags (e.g. "budget freeze", "pending merger") push risk to `HIGH`.

---

### 6.2 Resource Agent

**Role**  
Evaluate internal resource requirements on our side (SEs, CS, PS, support) and whether the organization has capacity to execute.

**Inputs from `lead_data`**
- `resource_needs`
- `timeline`
- Any indication of complexity or special support required.

**Output schema**
```json
{
  "score": 0,
  "resource_requirements": ["string"],
  "reasoning": "string"
}
```

- `score`: Resource feasibility score (0–100) from our perspective.
- `resource_requirements`: normalized list of resources required (e.g. "1x Solutions Engineer for 4 weeks").
- `reasoning`: explanation covering effort, risk, and feasibility.

**Prompt / behavior guidelines**
- Rule-based baseline:
  - Higher resource complexity and shorter timelines → lower score.
  - Standard, repeatable implementations → higher score.
- LLM optional: summarise requirements and produce a 0–100 score.

---

### 6.3 Strategy Agent (LLM)

**Role**  
Produce a concrete closing strategy and action plan, and estimate its effectiveness.

**Inputs from `lead_data`**
- All relevant fields (stakeholders, risks, timeline, etc.).
- Optionally, aggregated insights from previous stages (e.g. champion strength, market fit, competition score).

**Output format**
- Multi-phase strategic playbook with an embedded `STRATEGY_EFFECTIVENESS_SCORE` marker, for example:

```text
EXECUTIVE SUMMARY
This opportunity requires coordinated 3-phase execution...

STRATEGY_EFFECTIVENESS_SCORE: 79/100

PHASE 1: FOUNDATION BUILDING (Weeks 1-2)
...
```

Required marker:
- `STRATEGY_EFFECTIVENESS_SCORE: <int>/100`.

**Derived structured view (for internal parsing)**

```json
{
  "strategy_score": 0,
  "playbook": "full strategy document"
}
```

**Prompt / behavior guidelines**
- System prompt: act as an enterprise sales strategist/coach.
- User content: provide key context (stakeholders, risks, budget, technical fit, etc.).
- Require:
  - A short executive summary.
  - 2–3 phases with clear actions and ownership.
  - `STRATEGY_EFFECTIVENESS_SCORE` line.

---

## 7. Relationship to Stage Decision Rules

The agents above feed into stage-level rules (implemented elsewhere), but this document constrains their outputs so that rules remain simple and deterministic.

- **Stage 1 – Fit Assessment**
  - Inputs: `ICPAgent.score`, `BudgetAgent.score`, `MarketIntelligenceAgent.market_fit_score`.
  - Rule: `PROCEED` if **all three scores ≥ 70**, else `REJECT`.

- **Stage 2 – Win Probability**
  - Inputs: `CompetitionAgent.score`, `StakeholderAgent.champion_strength_score`, `TechnicalFitAgent.score`.
  - Rule: `PROCEED` if **average score ≥ 75** **AND** no individual score < 60, else `REJECT`.

- **Stage 3 – Strategy & Execution**
  - Inputs: `RiskAgent.risk_level`, `ResourceAgent.score`, `StrategyAgent.strategy_score`.
  - Rule: `QUALIFIED` if `risk_level ≤ MEDIUM` **AND** `resource_score ≥ 70` **AND** `strategy_score ≥ 70`, else `REJECT`.

---

## 8. Error Handling Expectations

To keep the pipeline robust and predictable, each agent should follow these guidelines when errors occur (LLM failure, parsing issues, missing critical fields):

- **Do not raise unhandled exceptions** from `evaluate(lead_data)`; instead:
  - Return a conservative default output.
  - Explicitly include error details in `reasoning`.

- **Conservative defaults** (suggested):
  - Scoring agents: `score = 0`, `recommendation = "REJECT"` with `reasoning` explaining the failure.
  - `RiskAgent`: `risk_level = "HIGH"` with concerns including an error note.
  - `ResourceAgent`: `score = 0` with explanation.
  - `StrategyAgent` / narrative agents: return a minimal narrative with a low effectiveness score (e.g. `strategy_score = 0`).

- **Stage-level behavior**
  - Stage decision rules may treat such conservative defaults as normal inputs, which typically leads to a `REJECT` outcome.

This ensures the pipeline always yields a structured, interpretable decision—even if one or more agents encounter issues—while erring on the side of rejecting questionable or underspecified opportunities.
