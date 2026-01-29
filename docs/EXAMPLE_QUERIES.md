# Example Queries and Use Cases

This document provides example queries across all system components.

## 1. Cypher Queries (Neo4j)

### 1.1 Root Cause Analysis

```cypher
// Find all CIs that the affected CI depends on (potential root causes)
MATCH (affected:ConfigurationItem {name: "prod-web-server-01"})
MATCH path = (affected)-[:DEPENDS_ON*1..5]->(dependency)
RETURN dependency.name, dependency.type, dependency.criticality, length(path) as depth
ORDER BY depth
```

### 1.2 Blast Radius Calculation

```cypher
// Find all CIs and services that would be affected if a CI fails
MATCH (source:ConfigurationItem {name: "prod-postgres-primary"})
OPTIONAL MATCH (dependent)-[:DEPENDS_ON*1..5]->(source)
WITH source, collect(DISTINCT dependent) as affected
OPTIONAL MATCH (svc:Service)-[:DEPENDS_ON*1..5]->(source)
RETURN source.name, size(affected) as affected_cis, collect(DISTINCT svc.name) as affected_services
```

### 1.3 Orphaned CI Detection

```cypher
// Find CIs with no incoming or outgoing relationships
MATCH (ci:ConfigurationItem)
WHERE NOT (ci)-[:DEPENDS_ON]-()
  AND NOT (ci)<-[:DEPENDS_ON]-()
  AND ci.status = 'active'
RETURN ci.name, ci.type, ci.criticality
ORDER BY ci.criticality DESC
```

### 1.4 Critical Path Analysis

```cypher
// Find CIs that many services depend on
MATCH (ci:ConfigurationItem)
OPTIONAL MATCH (svc:Service)-[:DEPENDS_ON*1..5]->(ci)
WITH ci, count(DISTINCT svc) as service_count
WHERE service_count > 2
RETURN ci.name, ci.type, ci.criticality, service_count
ORDER BY service_count DESC
LIMIT 20
```

### 1.5 Change Impact Analysis

```cypher
// Find all CIs affected by a change
MATCH (c:Change {change_number: "CHG0005001"})-[:CHANGES]->(ci)
OPTIONAL MATCH (dependent)-[:DEPENDS_ON*1..3]->(ci)
RETURN c.title, ci.name, collect(DISTINCT dependent.name) as impacted_cis
```

### 1.6 Service Dependency Tree

```cypher
// Get complete dependency tree for a service
MATCH (svc:Service {name: "customer-portal"})
MATCH path = (svc)-[:DEPENDS_ON*1..5]->(dep)
RETURN svc.name,
       [node in nodes(path) | node.name] as dependency_chain,
       length(path) as depth
ORDER BY depth
```

### 1.7 Incident Pattern Detection

```cypher
// Find CIs with most incidents
MATCH (i:Incident)-[:IMPACTS]->(ci:ConfigurationItem)
WITH ci, count(i) as incident_count
WHERE incident_count > 2
RETURN ci.name, ci.type, incident_count
ORDER BY incident_count DESC
```

### 1.8 Change Risk Factors

```cypher
// Calculate risk factors for a CI
MATCH (ci:ConfigurationItem {name: "prod-postgres-primary"})
OPTIONAL MATCH (i:Incident)-[:IMPACTS|CAUSED_BY]->(ci)
OPTIONAL MATCH (c:Change)-[:CHANGES]->(ci)
OPTIONAL MATCH (dep)-[:DEPENDS_ON*1..3]->(ci)
RETURN ci.name, ci.criticality,
       count(DISTINCT i) as incident_count,
       count(DISTINCT c) as change_count,
       count(DISTINCT dep) as dependent_count
```

## 2. SQL Queries (PostgreSQL)

### 2.1 Incident Analytics

```sql
-- MTTR by severity
SELECT
    severity,
    COUNT(*) as incident_count,
    AVG(time_to_resolve_minutes) as avg_mttr,
    MIN(time_to_resolve_minutes) as min_mttr,
    MAX(time_to_resolve_minutes) as max_mttr
FROM incidents
WHERE status = 'resolved'
GROUP BY severity
ORDER BY severity;
```

### 2.2 Top Affected CIs

```sql
-- CIs with most incidents
SELECT
    ci.name,
    ci.ci_type,
    ci.criticality,
    COUNT(icl.incident_id) as incident_count
FROM configuration_items ci
JOIN incident_ci_links icl ON ci.id = icl.ci_id
GROUP BY ci.id, ci.name, ci.ci_type, ci.criticality
ORDER BY incident_count DESC
LIMIT 10;
```

### 2.3 Change Success Rate

```sql
-- Change success rate by type and risk level
SELECT
    change_type,
    risk_level,
    COUNT(*) as total_changes,
    SUM(CASE WHEN success = true THEN 1 ELSE 0 END) as successful,
    ROUND(SUM(CASE WHEN success = true THEN 1 ELSE 0 END)::decimal / COUNT(*) * 100, 2) as success_rate
FROM changes
WHERE status = 'completed'
GROUP BY change_type, risk_level
ORDER BY change_type, risk_level;
```

### 2.4 Incident Trends

```sql
-- Daily incident trends
SELECT
    DATE(reported_at) as incident_date,
    severity,
    COUNT(*) as count
FROM incidents
WHERE reported_at >= NOW() - INTERVAL '30 days'
GROUP BY DATE(reported_at), severity
ORDER BY incident_date, severity;
```

### 2.5 Team Performance

```sql
-- Team incident resolution performance
SELECT
    assigned_team,
    COUNT(*) as total_incidents,
    AVG(time_to_acknowledge_minutes) as avg_tta,
    AVG(time_to_resolve_minutes) as avg_ttr
FROM incidents
WHERE assigned_team IS NOT NULL
  AND status = 'resolved'
GROUP BY assigned_team
ORDER BY avg_ttr;
```

## 3. pgvector Semantic Search Queries

### 3.1 Similar Incident Search

```sql
-- Find similar incidents using vector similarity
SELECT
    i.incident_number,
    i.title,
    i.severity,
    1 - (ie.embedding <=> $query_embedding::vector) as similarity
FROM incident_embeddings ie
JOIN incidents i ON ie.incident_id = i.id
WHERE 1 - (ie.embedding <=> $query_embedding::vector) > 0.7
ORDER BY ie.embedding <=> $query_embedding::vector
LIMIT 5;
```

### 3.2 Resolution Knowledge Search

```sql
-- Find relevant resolutions
SELECT
    r.resolution_summary,
    r.resolution_steps,
    r.root_cause_category,
    i.incident_number,
    1 - (re.embedding <=> $query_embedding::vector) as similarity
FROM resolution_embeddings re
JOIN resolutions r ON re.resolution_id = r.id
JOIN incidents i ON r.incident_id = i.id
WHERE 1 - (re.embedding <=> $query_embedding::vector) > 0.7
ORDER BY re.embedding <=> $query_embedding::vector
LIMIT 5;
```

### 3.3 CI Semantic Search

```sql
-- Find CIs by description similarity
SELECT
    ci.name,
    ci.ci_type,
    ci.description,
    1 - (ce.embedding <=> $query_embedding::vector) as similarity
FROM ci_embeddings ce
JOIN configuration_items ci ON ce.ci_id = ci.id
WHERE ci.status = 'active'
ORDER BY ce.embedding <=> $query_embedding::vector
LIMIT 10;
```

## 4. Natural Language to System Behavior

### 4.1 Incident Investigation

**User Query:** "Our payment service is timing out. What could be causing this?"

**System Behavior:**
1. Incident Agent activated
2. Semantic search for similar past incidents
3. Graph traversal to find payment service dependencies
4. Root cause candidate analysis from dependency graph
5. Resolution recommendations retrieved
6. Generated analysis report with recommendations

### 4.2 Change Risk Assessment

**User Query:** "We need to upgrade the PostgreSQL database. What's the risk?"

**System Behavior:**
1. Risk Agent activated
2. Calculate blast radius for PostgreSQL CI
3. Retrieve historical incidents involving PostgreSQL
4. Check past change success rate
5. Identify all dependent services
6. Generate risk score and recommendation

### 4.3 Capacity Planning

**User Query:** "Is our Redis cluster at risk of running out of memory?"

**System Behavior:**
1. Capacity Agent activated
2. Retrieve current memory metrics for Redis CI
3. Analyze historical trend
4. Calculate saturation risk
5. Identify dependent services that would be affected
6. Generate capacity report with recommendations

### 4.4 Infrastructure Health Check

**User Query:** "Are there any orphaned or zombie services in our infrastructure?"

**System Behavior:**
1. Anomaly Agent activated
2. Query graph for CIs with no relationships
3. Find services with no recent activity
4. Identify critical path components
5. Generate anomaly report

## 5. Sample Agent Interaction Flow

### Full Incident Analysis Workflow

```python
from src.agents import AgentOrchestrator

# Initialize orchestrator
orchestrator = AgentOrchestrator()

# Define context
context = {
    "incident_description": "Production database connection pool exhausted causing API timeouts",
    "ci_ids": ["00000000-0000-0000-0000-ci-db-001"],
    "affected_ci_id": "00000000-0000-0000-0000-ci-db-001",
}

# Run full incident analysis workflow
results = orchestrator.run_workflow("full_incident_analysis", context)

# Get summary
summary = orchestrator.get_workflow_summary(results)
print(summary)
```

### RAG Query Example

```python
from src.rag import RAGEngine

# Initialize RAG engine
rag = RAGEngine()

# Analyze an incident
response = rag.analyze_incident(
    incident_description="Users reporting slow checkout times",
    affected_ci_id="00000000-0000-0000-0000-ci-app-001",
    top_k=5,
)

# Access results
print("Generated Analysis:")
print(response.generated_response.content)

print("\nSources Used:")
for source in response.generated_response.sources_used:
    print(f"  - {source}")
```
