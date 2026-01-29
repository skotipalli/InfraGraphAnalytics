# Data Models Documentation

## 1. PostgreSQL Schema

### 1.1 Core ITSM Tables

#### Configuration Items
```sql
CREATE TABLE configuration_items (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    ci_type VARCHAR(50) NOT NULL,  -- server, database, application, service, etc.
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    criticality VARCHAR(50) NOT NULL DEFAULT 'medium',
    description TEXT,
    owner VARCHAR(255),
    team VARCHAR(255),
    environment VARCHAR(50),  -- production, staging, development
    location VARCHAR(255),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_ci_type_status ON configuration_items(ci_type, status);
CREATE INDEX idx_ci_criticality ON configuration_items(criticality);
```

#### CI Relationships
```sql
CREATE TABLE ci_relationships (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_ci_id UUID NOT NULL REFERENCES configuration_items(id),
    target_ci_id UUID NOT NULL REFERENCES configuration_items(id),
    relationship_type VARCHAR(50) NOT NULL,  -- depends_on, hosts, provides, etc.
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(source_ci_id, target_ci_id, relationship_type)
);
```

#### Incidents
```sql
CREATE TABLE incidents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_number VARCHAR(50) NOT NULL UNIQUE,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    severity VARCHAR(20) NOT NULL,  -- sev1, sev2, sev3, sev4
    status VARCHAR(50) NOT NULL DEFAULT 'open',
    priority INTEGER NOT NULL DEFAULT 3,
    assigned_to VARCHAR(255),
    assigned_team VARCHAR(255),
    reported_at TIMESTAMP WITH TIME ZONE NOT NULL,
    acknowledged_at TIMESTAMP WITH TIME ZONE,
    resolved_at TIMESTAMP WITH TIME ZONE,
    closed_at TIMESTAMP WITH TIME ZONE,
    time_to_acknowledge_minutes INTEGER,
    time_to_resolve_minutes INTEGER,
    root_cause_summary TEXT,
    problem_id UUID REFERENCES problems(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

#### Changes
```sql
CREATE TABLE changes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    change_number VARCHAR(50) NOT NULL UNIQUE,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    change_type VARCHAR(50) NOT NULL,  -- standard, normal, emergency
    status VARCHAR(50) NOT NULL DEFAULT 'draft',
    risk_level VARCHAR(50) NOT NULL DEFAULT 'medium',
    risk_score FLOAT,
    impact_analysis TEXT,
    rollback_plan TEXT,
    requested_by VARCHAR(255) NOT NULL,
    assigned_to VARCHAR(255),
    approved_by VARCHAR(255),
    scheduled_start TIMESTAMP WITH TIME ZONE,
    scheduled_end TIMESTAMP WITH TIME ZONE,
    actual_start TIMESTAMP WITH TIME ZONE,
    actual_end TIMESTAMP WITH TIME ZONE,
    success BOOLEAN,
    post_implementation_review TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

### 1.2 Embedding Tables (pgvector)

```sql
CREATE TABLE incident_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id UUID NOT NULL UNIQUE REFERENCES incidents(id),
    content TEXT NOT NULL,
    embedding vector(1536) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_incident_embedding_vector
ON incident_embeddings USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

## 2. Neo4j Graph Model

### 2.1 Node Types

| Label | Properties | Description |
|-------|------------|-------------|
| `ConfigurationItem` | id, name, type, criticality, status | Base CI node |
| `Server` | hostname, os, ip_address | Physical/virtual server |
| `Database` | engine, version, storage_tb | Database instance |
| `Application` | language, framework, version | Application component |
| `Service` | tier, sla_target, owner | Business service |
| `Incident` | incident_number, severity, status | Incident record |
| `Change` | change_number, risk_level, status | Change request |
| `GraphSnapshot` | name, created_at, ci_count | Historical snapshot |

### 2.2 Relationship Types

| Type | Direction | Description |
|------|-----------|-------------|
| `DEPENDS_ON` | (A)-[:DEPENDS_ON]->(B) | A depends on B; A fails if B fails |
| `HOSTS` | (Server)-[:HOSTS]->(App) | Server hosts application |
| `PROVIDES` | (App)-[:PROVIDES]->(Service) | Application provides service |
| `CONNECTS_TO` | (A)-[:CONNECTS_TO]->(B) | Network connectivity |
| `STORES_DATA_IN` | (App)-[:STORES_DATA_IN]->(DB) | Data storage relationship |
| `LOAD_BALANCES` | (LB)-[:LOAD_BALANCES]->(Server) | Load balancing |
| `MEMBER_OF` | (Node)-[:MEMBER_OF]->(Cluster) | Cluster membership |
| `IMPACTS` | (Incident)-[:IMPACTS]->(CI) | Incident affects CI |
| `CAUSED_BY` | (Incident)-[:CAUSED_BY]->(CI) | CI caused incident |
| `CHANGES` | (Change)-[:CHANGES]->(CI) | Change modifies CI |

### 2.3 Visual Model

```
                    ┌─────────────┐
                    │   Service   │
                    │ (Tier 1)    │
                    └──────┬──────┘
                           │ DEPENDS_ON
              ┌────────────┼────────────┐
              │            │            │
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │   ALB    │ │   App    │ │   CDN    │
        └────┬─────┘ └────┬─────┘ └──────────┘
             │            │
    ┌────────┴────────┐   │
    │                 │   │ DEPENDS_ON
    ▼                 ▼   ▼
┌────────┐      ┌────────┐
│ Server │      │ Server │
│   01   │      │   02   │
└────────┘      └───┬────┘
                    │
          ┌─────────┼─────────┐
          │         │         │
          ▼         ▼         ▼
     ┌────────┐ ┌───────┐ ┌───────┐
     │ PG DB  │ │ Redis │ │  MQ   │
     │Primary │ │Cluster│ │       │
     └────────┘ └───────┘ └───────┘
```

## 3. Mapping Between PostgreSQL and Neo4j

| PostgreSQL Table | Neo4j Node | Sync Strategy |
|------------------|------------|---------------|
| `configuration_items` | `ConfigurationItem` + type label | Full sync on change |
| `ci_relationships` | Relationships | Full sync on change |
| `incidents` | `Incident` | Sync when created/updated |
| `changes` | `Change` | Sync when created/updated |

**Sync Rules:**
1. PostgreSQL is the source of truth for all data
2. Neo4j is a projection optimized for graph queries
3. Sync is triggered on data modification
4. Historical snapshots preserved in Neo4j for drift detection

## 4. Data Flow

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Raw Data   │────►│ PostgreSQL  │────►│   Neo4j     │
│  (CSV/JSON) │     │  (Primary)  │     │  (Graph)    │
└─────────────┘     └──────┬──────┘     └─────────────┘
                          │
                          │ Embedding Generation
                          ▼
                   ┌─────────────┐
                   │  pgvector   │
                   │ (Embeddings)│
                   └─────────────┘
```
