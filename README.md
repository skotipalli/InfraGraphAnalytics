# InfraGraphAnalytics

A graph-powered, AI-driven knowledge discovery platform for IT Infrastructure and Hosting Services.

## Overview

InfraGraphAnalytics correlates incidents, problems, changes, configuration items (CIs), dependencies, and resolutions to:
- Improve incident resolution speed
- Predict blast radius and downstream impact
- Recommend likely root causes and fixes
- Detect operational risks and inefficiencies
- Enable proactive infrastructure management

## Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                         Streamlit UI                                │
│  [Dashboard] [Incidents] [Changes] [Dependencies] [Capacity]       │
└────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────────┐
│                      Agentic Workflows                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐              │
│  │ Incident │ │   Risk   │ │ Capacity │ │ Anomaly  │              │
│  │  Agent   │ │  Agent   │ │  Agent   │ │  Agent   │              │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘              │
└────────────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
       ┌───────────┐   ┌───────────┐   ┌───────────┐
       │PostgreSQL │   │ pgvector  │   │   Neo4j   │
       │  (ITSM)   │   │(Embeddings)│   │  (Graph)  │
       └───────────┘   └───────────┘   └───────────┘
```

## Core Capabilities

| Capability | Description |
|------------|-------------|
| **Root Cause Analysis** | Graph traversal to identify likely root causes |
| **Blast Radius Prediction** | Predict impacted services during incidents |
| **Dependency Mapping** | End-to-end visibility of infrastructure |
| **Orphan Detection** | Identify unused or misconfigured services |
| **Change Risk Scoring** | Automated risk assessment for changes |
| **Capacity Analysis** | Predict future capacity risks |
| **Drift Detection** | Compare current state to baseline |
| **Knowledge Discovery** | AI-powered fix recommendations |

## Tech Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Database | PostgreSQL 15+ | Structured ITSM data storage |
| Vector Store | pgvector | Embeddings for semantic search |
| Graph Database | Neo4j 5.x | Dependency modeling, graph analytics |
| Backend | Python 3.11+ | Core application logic |
| RAG | LangChain + OpenAI/Local LLM | Retrieval-augmented generation |
| UI | Streamlit | Interactive dashboards |
| Containerization | Docker Compose | Local development |

## Quick Start

```bash
# 1. Clone and navigate
cd InfraGraphAnalytics

# 2. Start infrastructure (PostgreSQL + Neo4j)
docker-compose up -d

# 3. Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Configure environment
cp .env.example .env
# Edit .env with your OpenAI API key (optional for local LLM)

# 6. Initialize databases
python scripts/init_databases.py

# 7. Load sample data
python scripts/load_sample_data.py

# 8. Run the application
streamlit run src/ui/app.py
```

## Project Structure

```
InfraGraphAnalytics/
├── docs/                    # Architecture & design documentation
│   ├── ARCHITECTURE.md      # System architecture
│   ├── DATA_MODELS.md       # Database schemas
│   ├── AGENTIC_WORKFLOWS.md # Agent design
│   └── EXAMPLE_QUERIES.md   # Query examples
├── src/
│   ├── config/              # Configuration management
│   ├── models/              # SQLAlchemy models & Pydantic schemas
│   ├── database/            # PostgreSQL operations
│   ├── graph/               # Neo4j operations & analytics
│   ├── ingestion/           # ETL pipelines
│   ├── rag/                 # RAG components (retriever, generator)
│   ├── agents/              # Agentic AI workflows
│   └── ui/                  # Streamlit application
├── data/
│   └── samples/             # Sample JSON datasets
├── scripts/                 # Setup & maintenance scripts
├── docker/                  # Docker configurations
├── docker-compose.yml       # Local development setup
├── requirements.txt         # Python dependencies
└── .env.example             # Environment template
```

## Sample Data

The project includes realistic sample data for demonstration:
- **20 Configuration Items**: Servers, databases, applications, services
- **10 Incidents**: Various severities with root causes
- **10 Changes**: Different risk levels and outcomes
- **8 Resolutions**: Detailed fix documentation
- **25 CI Relationships**: Dependency graph

## Key Features Demo

### 1. Incident Root Cause Analysis
```python
from src.agents import AgentOrchestrator

orchestrator = AgentOrchestrator()
result = orchestrator.run_auto(
    "Our payment service is timing out during checkout"
)
print(result.final_answer)
```

### 2. Change Risk Assessment
```python
from src.rag import RAGEngine

rag = RAGEngine()
response = rag.assess_change_risk(
    change_description="Upgrade PostgreSQL from 15.2 to 15.4",
    affected_ci_ids=["ci-db-001"],
)
print(response.generated_response.content)
```

### 3. Blast Radius Calculation
```python
from src.graph import GraphAnalytics

analytics = GraphAnalytics()
result = analytics.calculate_blast_radius("ci-db-001")
print(f"Affected CIs: {result.total_impact_count}")
print(f"Affected Services: {[s.get('name') for s in result.affected_services]}")
```

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md) - System design and data flow
- [Data Models](docs/DATA_MODELS.md) - PostgreSQL and Neo4j schemas
- [Agentic Workflows](docs/AGENTIC_WORKFLOWS.md) - Agent design and examples
- [Example Queries](docs/EXAMPLE_QUERIES.md) - Cypher, SQL, and RAG queries

## Future Enhancements

- **Scaling**: Migration to ClickHouse for metrics at scale
- **Integrations**: ServiceNow, Datadog, PagerDuty APIs
- **Real-time**: Kafka/Flink for streaming incident detection
- **Advanced Analytics**: GNN for anomaly detection
- **Multi-tenancy**: Row-level security for enterprise deployment

## License

MIT License - See LICENSE for details
