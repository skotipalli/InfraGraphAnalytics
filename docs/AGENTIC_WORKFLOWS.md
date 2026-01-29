# Agentic Workflow Design

## 1. Agent Architecture Overview

InfraGraphAnalytics implements a multi-agent system where specialized agents handle different analysis tasks. Each agent follows a think-act-observe loop pattern.

```
┌─────────────────────────────────────────────────────────────┐
│                     Agent Orchestrator                       │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐           │
│  │   Router    │ │  Workflow   │ │   Result    │           │
│  │   (Query    │ │  Coordinator│ │  Aggregator │           │
│  │   Analysis) │ │             │ │             │           │
│  └─────────────┘ └─────────────┘ └─────────────┘           │
└─────────────────────────────────────────────────────────────┘
         │                   │                   │
         ▼                   ▼                   ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Incident   │    │    Risk     │    │  Capacity   │
│    Agent    │    │    Agent    │    │    Agent    │
└─────────────┘    └─────────────┘    └─────────────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │   Shared Tools   │
                    │ ─────────────── │
                    │ • Graph Queries │
                    │ • RAG Retrieval │
                    │ • DB Operations │
                    └─────────────────┘
```

## 2. Agent Specifications

### 2.1 Incident Agent

**Purpose:** Root cause analysis and incident investigation

**Available Tools:**
| Tool | Description |
|------|-------------|
| `search_similar_incidents` | Semantic search for past incidents |
| `find_root_cause_candidates` | Graph analysis for root causes |
| `calculate_blast_radius` | Impact analysis |
| `get_resolution_recommendations` | RAG-based fix suggestions |
| `get_ci_info` | CI details lookup |
| `get_incident_history` | Historical incidents for CI |

**Workflow:**
```
1. THINK: What information do I need?
   └── ACTION: search_similar_incidents(query)

2. THINK: What resolutions worked before?
   └── ACTION: get_resolution_recommendations(query)

3. THINK: What could be the root cause?
   └── ACTION: find_root_cause_candidates(ci_id)

4. THINK: What's the potential impact?
   └── ACTION: calculate_blast_radius(ci_id)

5. THINK: Do I have enough information?
   └── ACTION: finish → Generate Report
```

### 2.2 Risk Agent

**Purpose:** Change risk assessment and approval recommendations

**Available Tools:**
| Tool | Description |
|------|-------------|
| `calculate_risk_score` | Graph-based risk scoring |
| `analyze_blast_radius` | Impact if change fails |
| `get_change_history` | Past change success rate |
| `search_related_incidents` | Incidents from similar changes |
| `get_critical_dependencies` | High-criticality dependents |

**Workflow:**
```
1. THINK: What's the base risk of this CI?
   └── ACTION: calculate_risk_score(ci_id)

2. THINK: What could be affected if it fails?
   └── ACTION: analyze_blast_radius(ci_id)

3. THINK: How reliable are changes to this CI?
   └── ACTION: get_change_history(ci_id)

4. THINK: Have similar changes caused incidents?
   └── ACTION: search_related_incidents(description)

5. THINK: Generate risk assessment
   └── ACTION: finish → Risk Report with Recommendation
```

### 2.3 Capacity Agent

**Purpose:** Resource utilization and saturation prediction

**Available Tools:**
| Tool | Description |
|------|-------------|
| `get_current_metrics` | Latest metric values |
| `get_metric_history` | Historical trend data |
| `get_dependent_services` | Services affected by saturation |
| `analyze_saturation_risk` | Predict saturation timing |

### 2.4 Anomaly Agent

**Purpose:** Configuration drift and infrastructure anomalies

**Available Tools:**
| Tool | Description |
|------|-------------|
| `find_orphaned_cis` | CIs with no relationships |
| `find_zombie_services` | Inactive services |
| `detect_graph_drift` | Compare to baseline |
| `find_critical_path_cis` | Single points of failure |
| `get_relationship_summary` | Graph structure overview |

## 3. Multi-Step Reasoning Example

### Incident Analysis Flow

```
User Query: "Our payment service is timing out during checkout"

┌─────────────────────────────────────────────────────────────────┐
│ Step 1: THINK                                                    │
│ "I need to find similar past incidents to understand patterns"   │
│                                                                  │
│ ACTION: search_similar_incidents                                 │
│ INPUT: {"query": "payment service timeout checkout"}             │
│                                                                  │
│ OBSERVATION:                                                     │
│ - INC0001236: Payment service returning 503 errors (92% match)  │
│ - INC0001234: Database connection pool exhaustion (78% match)    │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 2: THINK                                                    │
│ "Similar incidents point to memory leaks and DB issues.          │
│  Let me get resolution recommendations."                         │
│                                                                  │
│ ACTION: get_resolution_recommendations                           │
│ INPUT: {"incident_description": "payment service timeout"}       │
│                                                                  │
│ OBSERVATION:                                                     │
│ - From INC0001236: Fixed memory leak, increased pod limits       │
│ - From INC0001234: Killed long queries, added pool limits        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 3: THINK                                                    │
│ "Now I should analyze dependencies to find root cause candidates"│
│                                                                  │
│ ACTION: find_root_cause_candidates                               │
│ INPUT: {"affected_ci_id": "ci-app-002"}                         │
│                                                                  │
│ OBSERVATION:                                                     │
│ - prod-postgres-primary: 85% confidence (recent changes)        │
│ - prod-redis-cluster: 60% confidence (memory pressure)          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 4: THINK                                                    │
│ "Let me calculate the blast radius to understand impact"         │
│                                                                  │
│ ACTION: calculate_blast_radius                                   │
│ INPUT: {"ci_id": "ci-app-002"}                                  │
│                                                                  │
│ OBSERVATION:                                                     │
│ - 5 CIs affected                                                 │
│ - 3 services impacted: customer-portal, mobile-api, admin       │
│ - Critical: customer-portal                                      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ Step 5: THINK                                                    │
│ "I have enough information to generate a complete analysis"      │
│                                                                  │
│ ACTION: finish                                                   │
│                                                                  │
│ FINAL OUTPUT: Incident Analysis Report                          │
│ - Likely root cause: Database connection issues or memory leak   │
│ - Recommended actions: Check DB connections, review memory usage │
│ - Impact: 3 services, including critical customer-portal         │
│ - Prevention: Implement connection pooling, memory limits        │
└─────────────────────────────────────────────────────────────────┘
```

## 4. Workflow Coordination

### 4.1 Full Incident Analysis Workflow

```python
# Orchestrator coordinates multiple agents
workflow_results = orchestrator.run_workflow(
    "full_incident_analysis",
    context={
        "incident_description": "Payment timeouts",
        "ci_ids": ["ci-app-002"],
    }
)

# Runs:
# 1. Incident Agent → Root cause analysis
# 2. Risk Agent → Impact assessment
# 3. Capacity Agent → Resource check
```

### 4.2 Change Review Workflow

```python
workflow_results = orchestrator.run_workflow(
    "change_review",
    context={
        "change_description": "Upgrade PostgreSQL",
        "ci_ids": ["ci-db-001"],
    }
)

# Runs:
# 1. Risk Agent → Risk assessment
# 2. Anomaly Agent → Pre-change health check
```

## 5. Agent State Machine

```
    ┌───────────┐
    │   IDLE    │
    └─────┬─────┘
          │ run()
          ▼
    ┌───────────┐
┌──►│ THINKING  │◄──┐
│   └─────┬─────┘   │
│         │         │
│         ▼         │
│   ┌───────────┐   │
│   │ EXECUTING │───┘
│   └─────┬─────┘
│         │
│   ┌─────┴─────┐
│   │           │
│   ▼           ▼
┌───────────┐ ┌───────────┐
│ COMPLETED │ │  FAILED   │
└───────────┘ └───────────┘
```

## 6. Error Handling

Each agent implements graceful degradation:

1. **Tool Failure:** Log error, continue with partial information
2. **LLM Failure:** Fall back to rule-based reasoning
3. **Database Failure:** Return cached/partial results
4. **Max Iterations:** Generate best-effort response

## 7. Extensibility

Adding a new agent:

```python
class NewAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="NewAgent")
        self._tools = self._initialize_tools()

    def _initialize_tools(self) -> dict[str, ToolDefinition]:
        return {
            "custom_tool": ToolDefinition(
                name="custom_tool",
                description="Description",
                parameters={...},
                handler=self._custom_handler,
            ),
        }

    def think(self, task: str, context: dict) -> dict:
        # Implement reasoning logic
        pass

    def execute_action(self, action: str, input: dict) -> dict:
        return self._tools[action].execute(**input)
```
