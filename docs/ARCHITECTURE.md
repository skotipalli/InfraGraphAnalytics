# InfraGraphAnalytics - Architecture Documentation

## 1. High-Level Architecture

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                    PRESENTATION LAYER                                   │
│  ┌──────────────────────────────────────────────────────────────────────────────────┐  │
│  │                            Streamlit Application                                  │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │  │
│  │  │  Dashboard  │  │  Incident   │  │   Change    │  │  Dependency Graph       │  │  │
│  │  │   Overview  │  │Investigation│  │Risk Scoring │  │  Visualization          │  │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                           │
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                    APPLICATION LAYER                                    │
│  ┌────────────────────────────────────────────────────────────────────────────────┐    │
│  │                             Agentic Workflow Engine                             │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │    │
│  │  │  Incident    │  │    Risk      │  │   Capacity   │  │   Anomaly    │       │    │
│  │  │    Agent     │  │    Agent     │  │    Agent     │  │    Agent     │       │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘       │    │
│  └────────────────────────────────────────────────────────────────────────────────┘    │
│                                           │                                             │
│  ┌────────────────────────────────────────────────────────────────────────────────┐    │
│  │                              RAG Engine                                         │    │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────────────┐ │    │
│  │  │ Document Loader │  │ Vector Retriever │  │ LLM Response Generator         │ │    │
│  │  │ & Chunker       │  │ (pgvector)       │  │ (OpenAI/Local)                  │ │    │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────────────────┘    │
│                                           │                                             │
│  ┌────────────────────────────────────────────────────────────────────────────────┐    │
│  │                           Graph Analytics Engine                                │    │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────────────┐ │    │
│  │  │ Path Finder     │  │ Impact Analyzer │  │ Anomaly Detector                │ │    │
│  │  │ (Root Cause)    │  │ (Blast Radius)  │  │ (Drift Detection)               │ │    │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────────────────┘    │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                           │
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                      DATA LAYER                                         │
│                                                                                         │
│  ┌────────────────────────┐  ┌────────────────────────┐  ┌────────────────────────┐   │
│  │      PostgreSQL        │  │       pgvector         │  │        Neo4j           │   │
│  │    (ITSM Data)         │  │     (Embeddings)       │  │   (Graph Database)     │   │
│  │                        │  │                        │  │                        │   │
│  │  • Incidents           │  │  • Incident vectors    │  │  • CI Nodes            │   │
│  │  • Problems            │  │  • Resolution vectors  │  │  • Service Nodes       │   │
│  │  • Changes             │  │  • CI description      │  │  • DEPENDS_ON edges    │   │
│  │  • Configuration Items │  │    vectors             │  │  • IMPACTS edges       │   │
│  │  • Metrics History     │  │  • Knowledge base      │  │  • CAUSED_BY edges     │   │
│  │  • Audit Logs          │  │    vectors             │  │  • Temporal snapshots  │   │
│  └────────────────────────┘  └────────────────────────┘  └────────────────────────┘   │
│                                                                                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                           │
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                   INGESTION LAYER                                       │
│  ┌────────────────────────────────────────────────────────────────────────────────┐    │
│  │                              ETL Pipelines                                      │    │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────────────┐ │    │
│  │  │ CSV/JSON Loader │  │ Graph Sync      │  │ Embedding Generator             │ │    │
│  │  │ → PostgreSQL    │  │ PG → Neo4j      │  │ Text → pgvector                 │ │    │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────────────────┘    │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Data Flow Architecture

### 2.1 Ingestion Flow

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Raw Data   │───►│    ETL      │───►│ PostgreSQL  │───►│   Neo4j     │
│ (CSV/JSON)  │    │  Pipeline   │    │  (Primary)  │    │  (Graph)    │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
                          │                  │
                          │                  ▼
                          │           ┌─────────────┐
                          └──────────►│  pgvector   │
                                      │ (Embeddings)│
                                      └─────────────┘
```

**Steps:**
1. Raw ITSM data (incidents, changes, CIs) loaded from CSV/JSON
2. Data validated and normalized via ETL pipeline
3. Structured data stored in PostgreSQL (source of truth)
4. Graph relationships extracted and synced to Neo4j
5. Text fields embedded and stored in pgvector for semantic search

### 2.2 Query Flow

```
┌─────────────┐    ┌─────────────┐    ┌─────────────────────────────────┐
│   User      │───►│  Streamlit  │───►│        Agentic Engine           │
│   Query     │    │     UI      │    │  ┌───────────────────────────┐  │
└─────────────┘    └─────────────┘    │  │      Agent Router         │  │
                                      │  └───────────────────────────┘  │
                                      │         │         │             │
                                      │         ▼         ▼             │
                                      │  ┌──────────┐ ┌──────────┐     │
                                      │  │ RAG      │ │ Graph    │     │
                                      │  │ Retrieval│ │ Queries  │     │
                                      │  └──────────┘ └──────────┘     │
                                      └─────────────────────────────────┘
                                                │
                                                ▼
                                      ┌─────────────────┐
                                      │  LLM Response   │
                                      │  Generation     │
                                      └─────────────────┘
```

### 2.3 RAG Pipeline Flow

```
┌──────────────────────────────────────────────────────────────────────────┐
│                            RAG Pipeline                                   │
│                                                                           │
│  ┌─────────┐    ┌─────────────┐    ┌─────────────┐    ┌──────────────┐  │
│  │  Query  │───►│  Embedding  │───►│  pgvector   │───►│  Top-K       │  │
│  │         │    │  (OpenAI)   │    │  Similarity │    │  Results     │  │
│  └─────────┘    └─────────────┘    └─────────────┘    └──────────────┘  │
│                                                              │           │
│                                                              ▼           │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                    Context Assembly                              │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │    │
│  │  │  Semantic   │  │   Graph     │  │     Structured          │  │    │
│  │  │  Results    │ +│  Context    │ +│     Data                │  │    │
│  │  └─────────────┘  └─────────────┘  └─────────────────────────┘  │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                     │                                    │
│                                     ▼                                    │
│                          ┌─────────────────┐                            │
│                          │   LLM Prompt    │                            │
│                          │   + Context     │                            │
│                          └─────────────────┘                            │
│                                     │                                    │
│                                     ▼                                    │
│                          ┌─────────────────┐                            │
│                          │   Generated     │                            │
│                          │   Response      │                            │
│                          └─────────────────┘                            │
└──────────────────────────────────────────────────────────────────────────┘
```

## 3. Component Responsibilities

### 3.1 PostgreSQL (Relational Store)

**Purpose:** Single source of truth for all ITSM data

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `incidents` | Incident records | id, title, description, severity, status, created_at, resolved_at |
| `problems` | Problem records linked to incidents | id, title, root_cause, incidents[] |
| `changes` | Change requests | id, title, type, risk_level, status, scheduled_at |
| `configuration_items` | CI inventory | id, name, type, status, criticality, metadata |
| `ci_relationships` | CI dependencies (mirrored to Neo4j) | source_ci_id, target_ci_id, relationship_type |
| `metrics` | Time-series CI metrics | ci_id, metric_name, value, timestamp |
| `resolutions` | Incident resolution knowledge | id, incident_id, steps, root_cause_summary |

### 3.2 pgvector (Vector Store)

**Purpose:** Semantic search over unstructured text

| Collection | Content Embedded | Use Case |
|------------|------------------|----------|
| `incident_embeddings` | Incident title + description | Find similar past incidents |
| `resolution_embeddings` | Resolution steps + summaries | Recommend fixes |
| `ci_embeddings` | CI name + description + metadata | Semantic CI search |
| `knowledge_embeddings` | Runbooks, documentation | Knowledge retrieval |

### 3.3 Neo4j (Graph Database)

**Purpose:** Relationship traversal and graph analytics

| Node Type | Properties | Purpose |
|-----------|------------|---------|
| `ConfigurationItem` | id, name, type, criticality | CI representation |
| `Service` | id, name, tier, owner | Business service |
| `Application` | id, name, version, team | Application component |
| `Server` | id, hostname, os, environment | Infrastructure |
| `Incident` | id, severity, status, created_at | Incident node |
| `Change` | id, type, risk_level, status | Change node |

| Relationship | Direction | Meaning |
|--------------|-----------|---------|
| `DEPENDS_ON` | (A)-[:DEPENDS_ON]->(B) | A depends on B |
| `HOSTS` | (Server)-[:HOSTS]->(Application) | Server hosts application |
| `PROVIDES` | (Application)-[:PROVIDES]->(Service) | App provides service |
| `IMPACTS` | (Incident)-[:IMPACTS]->(CI) | Incident affects CI |
| `CAUSED_BY` | (Incident)-[:CAUSED_BY]->(CI) | CI caused incident |
| `CHANGES` | (Change)-[:CHANGES]->(CI) | Change modifies CI |

## 4. Design Trade-offs

### 4.1 Dual Database Strategy (PostgreSQL + Neo4j)

**Decision:** Use PostgreSQL as source of truth, sync to Neo4j for graph queries

**Rationale:**
- PostgreSQL provides ACID guarantees for ITSM data integrity
- Neo4j excels at relationship traversal (5-10x faster for deep traversals)
- pgvector integrates natively with PostgreSQL, avoiding third store
- Trade-off: Sync complexity vs query performance

**Alternative Considered:** Neo4j only
- Rejected because: Weaker support for complex aggregations, less mature vector support

### 4.2 Embedding Strategy

**Decision:** Use pgvector in PostgreSQL rather than separate vector DB (Pinecone, Weaviate)

**Rationale:**
- Reduces infrastructure complexity (one less service)
- Joins between vectors and relational data without ETL
- Sufficient performance for expected scale (<1M vectors)
- Trade-off: Less specialized than dedicated vector DB

### 4.3 UI Choice: Streamlit over Gradio

**Decision:** Streamlit

**Rationale:**
- Better support for complex multi-page dashboards
- Native charting (Plotly, Altair integration)
- Session state management for multi-step workflows
- Larger ecosystem of components (st-agraph for graph viz)
- Trade-off: Slightly more boilerplate than Gradio for simple UIs

### 4.4 Agent Architecture

**Decision:** Custom Python agents over LangChain agents

**Rationale:**
- More control over execution flow and error handling
- Easier debugging and observability
- Use LangChain for primitives (chains, retrievers) but not agent orchestration
- Trade-off: More code to write, but clearer execution paths

## 5. Scaling Considerations

### Current Design (Demo Scale)
- Single PostgreSQL instance
- Single Neo4j instance
- In-process embedding generation
- Streamlit for UI

### Production Evolution Path

| Component | Current | Scaled |
|-----------|---------|--------|
| PostgreSQL | Single node | Read replicas + connection pooling (PgBouncer) |
| Neo4j | Single node | Neo4j Cluster (3+ nodes) |
| Embeddings | Synchronous | Async queue (Celery/Redis) |
| Vector Search | pgvector | Dedicated vector DB if >10M vectors |
| UI | Streamlit | FastAPI + React if high concurrency needed |
| Time-series | PostgreSQL | ClickHouse for metrics at scale |

## 6. Security Considerations

- All database credentials via environment variables
- No secrets in code or version control
- Connection encryption (TLS) for all database connections
- Row-level security in PostgreSQL for multi-tenancy (future)
- Audit logging for all data modifications
