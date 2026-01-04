# QualifyAI - AI-Powered Lead Qualification System

A 3-stage lead qualification pipeline with 9 specialized AI agents that evaluates sales opportunities using Azure OpenAI GPT-4o.

## Overview

QualifyAI automatically qualifies sales leads through three sequential stages:

1. **Fit Assessment** - ICP fit, budget capacity, market intelligence
2. **Win Probability** - Competition, stakeholders, technical compatibility  
3. **Strategy Execution** - Risk assessment, resource allocation, closing strategy

Each stage runs 3 agents concurrently using async/await. Stages execute sequentially with early termination on rejection.

**Key Features:**
- ✅ All 9 agents use real LLM calls (Azure OpenAI GPT-4o)
- ✅ Concurrent agent execution within stages
- ✅ Sequential stage execution with early rejection
- ✅ TOML-based configuration for easy tuning
- ✅ Comprehensive error handling and logging

---

## Setup Instructions

### 1. Install Dependencies

```bash
# Clone the repository
git clone <your-repo-url>
cd ruby-assessment

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
make install
# Or manually: pip install -r requirements.txt
```

### 2. Configure API Keys

This system requires **Azure OpenAI** credentials:

```bash
# Copy example environment file
cp .env.example .env
```

Edit `.env` with your Azure OpenAI credentials:

```bash
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_DEPLOYMENT=gpt-4o
AZURE_OPENAI_API_VERSION=2024-08-01-preview
```

### 3. Verify Setup

```bash
# Test configuration
make qualify SCENARIO=perfect_lead
```

---

## Architecture Overview

### System Design

QualifyAI implements a **3-stage sequential pipeline** where each stage runs **3 agents concurrently**:

```
Lead Input → Stage 1 (Fit) → Stage 2 (Win Probability) → Stage 3 (Strategy) → QUALIFIED
                ↓                    ↓                         ↓
            REJECTED             REJECTED                  REJECTED
```

### Stage & Agent Interaction

**Stage Orchestration:**
- Stages execute sequentially (Stage 1 → Stage 2 → Stage 3)
- Each stage runs 3 agents concurrently using `asyncio.gather()`
- Early termination: Pipeline stops at first rejection
- Each stage has unique decision rules

**Agent Execution:**
- All agents within a stage run in parallel
- Each agent makes independent LLM calls to Azure OpenAI
- Agents return structured results (scores, narratives, or risk assessments)
- Stage aggregator combines agent results and applies decision rules

**Decision Flow:**
1. **Stage 1 (Fit Assessment)**: Unanimous approval required (all scores ≥ 70)
2. **Stage 2 (Win Probability)**: Weighted average ≥ 75 AND no score < 60
3. **Stage 3 (Strategy)**: Multi-criteria (Risk ≤ MEDIUM, Resources ≥ 70, Strategy ≥ 70)

### Component Architecture

```
src/
├── agents/              # 9 specialized agents (3 per stage)
│   ├── fit_assessment/
│   │   ├── ideal_customer_profile.py
│   │   ├── budget_capacity.py
│   │   ├── market_intelligence.py
│   │   └── config/      # TOML configs with prompts
│   ├── win_probability/
│   │   ├── competitive_landscape.py
│   │   ├── stakeholder_mapping.py
│   │   ├── technical_compatibility.py
│   │   └── config/
│   └── strategy_execution/
│       ├── risk_assessment.py
│       ├── resource_allocation.py
│       ├── closing_strategy.py
│       └── config/
├── stages/              # 3 stage orchestrators
│   ├── fit_assessment/
│   ├── win_probability/
│   └── strategy_execution/
├── orchestration/       # Pipeline orchestration
│   ├── orchestrator.py       # Main pipeline
│   ├── stage_orchestrator.py # Stage execution
│   ├── strategies.py         # Decision strategies
│   └── aggregator.py         # Result aggregation
├── schemas/             # Pydantic models
│   ├── results.py            # Agent result schemas
│   └── structured_outputs.py # LLM structured outputs
├── infrastructure/      # Base classes & config
│   ├── base_agent.py         # Agent base classes
│   ├── agent_config.py       # TOML config loader
│   └── logging_config.py     # Logging setup
├── protocols/           # Protocols & enums
│   └── agent.py              # Agent protocols
├── models.py            # LeadData model
├── autogen_runtime.py   # LLM client wrapper
└── app.py               # CLI entry point
```

---

## Design Decisions

### Key Architectural Choices

**1. TOML-Based Agent Configuration**
- **Decision**: Externalize prompts and LLM settings to TOML files
- **Why**: Enables prompt tuning without code changes, easier experimentation
- **Tradeoff**: Additional file I/O, but worth it for maintainability
- **Location**: Each agent has `config/<agent_name>.toml` with system prompts, temperature, max tokens

**2. Async/Await for Concurrent Execution**
- **Decision**: Use Python's native async/await with `asyncio.gather()`
- **Why**: Simple, no external dependencies, efficient for I/O-bound LLM calls
- **Tradeoff**: Single-threaded (no true parallelism), but LLM calls are I/O-bound so this is optimal
- **Implementation**: Agents run concurrently within stages, stages run sequentially

**3. Three Agent Result Types**
- **Decision**: Different output schemas for different agent types
  - `ScoredAgentResult`: Numeric scores (ICP, Budget, Competition, Technical)
  - `NarrativeAgentResult`: Text analysis (Market Intelligence, Stakeholder, Strategy)
  - `RiskAgentResult`: Risk levels and concerns (Risk Assessment)
  - `ResourceAgentResult`: Resource requirements (Resource Allocation)
- **Why**: Matches natural output format for each agent's role
- **Tradeoff**: More complex type system, but more expressive and type-safe

**4. Stage-Specific Decision Strategies**
- **Decision**: Each stage uses different aggregation logic
  - Stage 1: Unanimous (all must pass)
  - Stage 2: Weighted average with minimum threshold
  - Stage 3: Multi-criteria (risk + resources + strategy)
- **Why**: Different stages require different evaluation approaches
- **Tradeoff**: More complex than single rule, but more accurate qualification

**5. Azure OpenAI with Structured Outputs**
- **Decision**: Use Azure OpenAI's `response_format` for structured outputs where applicable
- **Why**: More reliable parsing, type-safe responses, reduces parsing errors
- **Tradeoff**: Requires specific API version, but significantly improves reliability
- **Implementation**: Used for agents requiring structured data extraction

**6. Early Termination on Rejection**
- **Decision**: Stop pipeline immediately when any stage rejects
- **Why**: Saves API costs, reduces latency for unqualified leads
- **Tradeoff**: Don't get full evaluation data for rejected leads, but that's acceptable

**7. Pydantic for Data Validation**
- **Decision**: Use Pydantic models for all data structures
- **Why**: Runtime validation, type safety, automatic serialization
- **Tradeoff**: Slight performance overhead, but worth it for reliability

### Technology Stack Rationale

- **Python 3.11+**: Native async/await, type hints, modern features
- **Azure OpenAI**: Enterprise-grade, reliable, supports structured outputs
- **Pydantic**: Best-in-class data validation for Python
- **TOML**: Human-readable config format, native Python support (3.11+)
- **asyncio**: Native async support, no external dependencies needed

---

## Running the System

### Basic Usage

```bash
# Run default scenario (perfect lead)
make qualify

# Run specific test scenario
make qualify SCENARIO=perfect_lead
make qualify SCENARIO=stage1_reject
make qualify SCENARIO=stage2_reject
make qualify SCENARIO=stage3_reject
make qualify SCENARIO=borderline_pass

# Run custom lead file
make qualify LEAD=path/to/your/lead.json

# Show verbose output with agent details
make qualify SCENARIO=perfect_lead VERBOSE=1

# Enable detailed logs (DEBUG level shows LLM calls, prompts, responses)
LOG_LEVEL=DEBUG make qualify SCENARIO=perfect_lead

# Enable INFO level logs (shows execution flow)
LOG_LEVEL=INFO make qualify SCENARIO=perfect_lead

# Combine verbose output with logs
LOG_LEVEL=DEBUG make qualify SCENARIO=perfect_lead VERBOSE=1

# Save results as JSON
make qualify SCENARIO=perfect_lead --json-out results.json
```

### Log Levels

Control logging verbosity with the `LOG_LEVEL` environment variable:

- **`WARNING`** (default): Only warnings and errors
- **`INFO`**: Execution flow, stage transitions, decisions
- **`DEBUG`**: Full details including LLM prompts, responses, token usage

**Examples:**
```bash
# See all LLM interactions and agent execution details
LOG_LEVEL=DEBUG make qualify SCENARIO=perfect_lead

# See execution flow without LLM details
LOG_LEVEL=INFO make qualify SCENARIO=perfect_lead

# Minimal output (default)
make qualify SCENARIO=perfect_lead
```

### Running Test Cases

The system includes 5 required test scenarios plus 26 additional synthetic leads:

**Required Test Cases:**
1. **Perfect Lead** (`perfect_lead.json`) - Passes all 3 stages → QUALIFIED
2. **Stage 1 Rejection** (`stage1_reject.json`) - Fails on budget/ICP → REJECTED at Stage 1
3. **Stage 2 Rejection** (`stage2_reject.json`) - Low win probability → REJECTED at Stage 2
4. **Stage 3 Rejection** (`stage3_reject.json`) - High risk/low resources → REJECTED at Stage 3
5. **Borderline Pass** (`borderline_pass.json`) - Barely meets thresholds → QUALIFIED

**Run all test scenarios:**
```bash
# Run each scenario
for scenario in perfect_lead stage1_reject stage2_reject stage3_reject borderline_pass; do
    echo "\n=== Testing: $scenario ==="
    make qualify SCENARIO=$scenario
done
```

### Available Commands

```bash
make install      # Install dependencies
make lint         # Run pylint
make format       # Format code with black
make qualify      # Run qualification pipeline
make clean        # Clean cache files
```

---

## Example Output

### Complete Pipeline Run: Perfect Lead

Here's an actual run showing a lead passing through all 3 stages:

```bash
$ make qualify SCENARIO=perfect_lead

Validating Azure OpenAI configuration... 
✓ Azure OpenAI configuration valid 
Running QualifyAI qualification... 

================================================================================
                         QUALIFYAI RESULT: perfect_lead                         
================================================================================

✅ FINAL DECISION: QUALIFIED

STAGE RESULTS:
--------------------------------------------------------------------------------
✅ Stage: Fit Assessment                 PASS     (avg: 94, min: 92)
   └─ All criteria met. Scores: [95, 92, 75] (threshold: 70)...
✅ Stage: Win Probability Assessment     PASS     (avg: 84, min: 78)
   └─ Win probability acceptable. Average: 84.3 (>= 75), Min: 78 (>= 60)...
✅ Stage: Strategy & Execution Planning  PASS     
   └─ Clear path to close identified. Risk: medium, Resources: 75 (>= 70), Strategy: 85 (>= 70)...
--------------------------------------------------------------------------------

SUMMARY:
  Lead QUALIFIED after passing all 3 stages.
  All evaluation criteria met successfully.

  Total execution time: 42002ms (42.0s)

================================================================================
```

**What happened:**
1. **Stage 1 (Fit Assessment)**: All 3 agents scored ≥70 (ICP: 95, Budget: 92, Market: 75)
2. **Stage 2 (Win Probability)**: Average 84.3 ≥75 and minimum 78 ≥60 (Competition: 82, Stakeholder: 90, Technical: 78)
3. **Stage 3 (Strategy)**: Risk=MEDIUM, Resources=75, Strategy=85 all met criteria
4. **Result**: Lead QUALIFIED and ready for sales engagement

### Stage 1 Rejection Example

```bash
$ make qualify LEAD=tests/data/leads/synthetic_poor_fit_01.json

Validating Azure OpenAI configuration... 
✓ Azure OpenAI configuration valid 
Running QualifyAI qualification... 

================================================================================
                    QUALIFYAI RESULT: synthetic_poor_fit_01                     
================================================================================

❌ FINAL DECISION: REJECT

STAGE RESULTS:
--------------------------------------------------------------------------------
❌ Stage: Fit Assessment                 REJECT   (avg: 32, min: 20)
   └─ Failed to meet threshold. Failing scores: [20, 45, 45] (threshold: 70)...
--------------------------------------------------------------------------------

SUMMARY:
  Lead REJECTED at Fit Assessment.
  Reason: Failed to meet threshold. Failing scores: [20, 45, 45] (threshold: 70)

  Total execution time: 16996ms (17.0s)

================================================================================
```

**What happened:**
- Multiple agents scored below threshold (ICP: 20, Budget: 45, Market: 45)
- Pipeline terminated early - Stages 2 and 3 never executed
- Saved ~25 seconds and 6 LLM calls by early termination
- Exit code 1 indicates rejection (useful for CI/CD pipelines)

---

## Assumptions & Limitations

### Assumptions Made

**1. Lead Data Quality**
- Assumed lead data contains reasonably complete information
- Missing fields are handled gracefully but may reduce confidence scores
- No external data enrichment (e.g., no web scraping or API lookups)

**2. LLM Reliability**
- Assumed Azure OpenAI GPT-4o provides consistent, high-quality responses
- Structured outputs reduce but don't eliminate parsing errors
- Fallback logic handles malformed responses

**3. Evaluation Criteria**
- Threshold values (70, 75, etc.) are configurable but currently hardcoded in decision strategies
- Assumed these thresholds are appropriate for the business context
- No A/B testing or threshold optimization implemented

**4. Synchronous Execution**
- Assumed CLI usage is acceptable (no API server)
- Each qualification runs to completion before next one starts
- No job queue or background processing

**5. Single Tenant**
- No multi-tenancy support
- All agents share same Azure OpenAI credentials
- No per-customer configuration or customization

### Current Limitations

**1. Scalability**
- ❌ Single-threaded execution (one lead at a time)
- ❌ No distributed processing or task queue
- ❌ No horizontal scaling capability
- **Impact**: Can't handle high-volume lead processing
- **Production Fix**: Add Celery + Redis for async job processing

**2. State Management**
- ❌ No persistent state (results lost after run)
- ❌ No conversation history or context retention
- ❌ Can't resume failed evaluations
- **Impact**: Must re-run entire pipeline on failure
- **Production Fix**: Add Redis/PostgreSQL for state persistence

**3. Observability**
- ❌ Basic logging only (no distributed tracing)
- ❌ No metrics collection (token usage, latency, success rates)
- ❌ No real-time monitoring or alerting
- **Impact**: Hard to debug issues in production
- **Production Fix**: Add OpenTelemetry + Jaeger for tracing

**4. Cost Optimization**
- ❌ No caching of similar evaluations
- ❌ Every run makes 9 LLM calls (expensive)
- ❌ No semantic caching for repeated queries
- **Impact**: High API costs for similar leads
- **Production Fix**: Add Redis-based semantic caching (40-60% cost reduction)

**5. Error Handling**
- ⚠️ Basic retry logic only
- ❌ No circuit breaker for API failures
- ❌ No graceful degradation (all agents required)
- **Impact**: Single agent failure fails entire pipeline
- **Production Fix**: Add circuit breakers and optional agents

**6. Configuration**
- ⚠️ Thresholds hardcoded in strategy classes
- ❌ No runtime configuration updates
- ❌ No A/B testing framework
- **Impact**: Requires code changes to tune thresholds
- **Production Fix**: Move thresholds to database with admin UI

**7. Testing**
- ⚠️ Integration tests only (no unit tests)
- ❌ No mocking for LLM calls in tests
- ❌ Tests require real API credentials
- **Impact**: Slow tests, API costs for testing
- **Production Fix**: Add unit tests with mocked LLM responses

### What I'd Improve With More Time

**High Priority (Next 2-3 days):**
1. **Add unit tests** with mocked LLM responses
2. **Implement semantic caching** for cost reduction
3. **Add API server** (FastAPI) for async job submission
4. **Persistent storage** for results (PostgreSQL)
5. **Better error handling** with retries and circuit breakers

**Medium Priority (Next week):**
6. **Metrics and monitoring** (Prometheus + Grafana)
7. **Distributed tracing** (OpenTelemetry + Jaeger)
8. **Task queue** (Celery + RabbitMQ) for scalability
9. **Admin UI** for threshold tuning and configuration
10. **Webhook support** for result notifications

**Low Priority (Future):**
11. **Multi-agent collaboration** (agents can consult each other)
12. **External data enrichment** (web scraping, API integrations)
13. **A/B testing framework** for threshold optimization
14. **Multi-tenancy** support with per-customer configs
15. **Real-time streaming** of agent outputs (WebSocket/SSE)

---

## Decision Rules

- **Stage 1 (Fit Assessment)**: All 3 scores ≥ 70 (unanimous approval)
- **Stage 2 (Win Probability)**: Average ≥ 75 AND minimum ≥ 60
- **Stage 3 (Strategy)**: Risk ≤ MEDIUM AND resources ≥ 70 AND strategy ≥ 70

