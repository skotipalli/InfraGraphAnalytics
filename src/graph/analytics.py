"""Graph analytics for infrastructure analysis."""

from typing import Any, Optional
from dataclasses import dataclass

from .connection import get_neo4j_connection


@dataclass
class BlastRadiusResult:
    """Result of blast radius analysis."""

    source_ci: dict[str, Any]
    affected_cis: list[dict[str, Any]]
    affected_services: list[dict[str, Any]]
    total_impact_count: int
    critical_impact_count: int
    max_depth: int


@dataclass
class RootCauseCandidate:
    """A potential root cause from graph analysis."""

    ci: dict[str, Any]
    confidence_score: float
    path_to_incident: list[dict[str, Any]]
    incident_history_count: int
    reasoning: str


class GraphAnalytics:
    """Graph-based analytics for infrastructure analysis."""

    def __init__(self):
        self.conn = get_neo4j_connection()

    # ==================== Blast Radius Analysis ====================

    def calculate_blast_radius(
        self,
        ci_id: str,
        max_depth: int = 5,
    ) -> BlastRadiusResult:
        """
        Calculate the blast radius if a CI fails.
        Traverses DEPENDS_ON relationships in reverse to find affected CIs.
        """
        # Find all CIs that depend on the source CI (directly or transitively)
        query = """
        MATCH (source:ConfigurationItem {id: $ci_id})
        OPTIONAL MATCH path = (affected:ConfigurationItem)-[:DEPENDS_ON*1..5]->(source)
        WHERE affected <> source
        WITH source, affected, length(path) as depth
        RETURN source,
               collect(DISTINCT {
                   ci: affected,
                   depth: depth,
                   criticality: affected.criticality
               }) as affected_cis
        """

        params = {"ci_id": ci_id, "max_depth": max_depth}
        results = self.conn.execute_query(query, params)

        if not results:
            return BlastRadiusResult(
                source_ci={},
                affected_cis=[],
                affected_services=[],
                total_impact_count=0,
                critical_impact_count=0,
                max_depth=0,
            )

        result = results[0]
        source_ci = dict(result["source"]) if result["source"] else {}
        affected = [a for a in result["affected_cis"] if a["ci"]]

        # Find affected services
        service_query = """
        MATCH (source:ConfigurationItem {id: $ci_id})
        MATCH path = (svc:Service)-[:DEPENDS_ON*1..5]->(source)
        RETURN DISTINCT svc
        """
        service_results = self.conn.execute_query(service_query, {"ci_id": ci_id})
        affected_services = [dict(r["svc"]) for r in service_results if r.get("svc")]

        critical_count = sum(
            1 for a in affected if a.get("criticality") == "critical"
        )
        max_depth_found = max((a.get("depth", 0) for a in affected), default=0)

        return BlastRadiusResult(
            source_ci=source_ci,
            affected_cis=[dict(a["ci"]) for a in affected if a["ci"]],
            affected_services=affected_services,
            total_impact_count=len(affected),
            critical_impact_count=critical_count,
            max_depth=max_depth_found,
        )

    def get_dependency_chain(
        self,
        source_ci_id: str,
        target_ci_id: str,
    ) -> list[dict[str, Any]]:
        """Find the shortest dependency path between two CIs."""
        query = """
        MATCH path = shortestPath(
            (source:ConfigurationItem {id: $source_id})-[:DEPENDS_ON*]->
            (target:ConfigurationItem {id: $target_id})
        )
        RETURN [node in nodes(path) | {
            id: node.id,
            name: node.name,
            type: node.type,
            criticality: node.criticality
        }] as chain
        """

        results = self.conn.execute_query(query, {
            "source_id": source_ci_id,
            "target_id": target_ci_id,
        })

        return results[0]["chain"] if results else []

    # ==================== Root Cause Analysis ====================

    def find_root_cause_candidates(
        self,
        incident_ci_id: str,
        max_depth: int = 5,
    ) -> list[RootCauseCandidate]:
        """
        Find potential root cause CIs for an incident.
        Looks at:
        1. Direct dependencies
        2. CIs with recent changes
        3. CIs with historical incidents
        """
        # Find dependencies with incident/change history
        query = """
        MATCH (affected:ConfigurationItem {id: $ci_id})
        MATCH path = (affected)-[:DEPENDS_ON*1..5]->(dependency:ConfigurationItem)
        WITH dependency, length(path) as depth, path

        // Count historical incidents on this CI
        OPTIONAL MATCH (i:Incident)-[:IMPACTS|CAUSED_BY]->(dependency)
        WITH dependency, depth, path, count(DISTINCT i) as incident_count

        // Check for recent changes
        OPTIONAL MATCH (c:Change)-[:CHANGES]->(dependency)
        WHERE c.status IN ['completed', 'in_progress']
        WITH dependency, depth, path, incident_count, count(DISTINCT c) as change_count

        // Calculate a simple confidence score
        WITH dependency, depth, path, incident_count, change_count,
             (1.0 / depth) * 0.3 +
             CASE WHEN incident_count > 0 THEN 0.3 ELSE 0 END +
             CASE WHEN change_count > 0 THEN 0.3 ELSE 0 END +
             CASE WHEN dependency.criticality = 'critical' THEN 0.1 ELSE 0 END
             as confidence

        RETURN dependency as ci,
               confidence,
               [n in nodes(path) | {id: n.id, name: n.name}] as path,
               incident_count,
               change_count,
               depth

        ORDER BY confidence DESC
        LIMIT 10
        """

        results = self.conn.execute_query(query, {"ci_id": incident_ci_id})

        candidates = []
        for r in results:
            if not r.get("ci"):
                continue

            ci_dict = dict(r["ci"])
            reasoning_parts = []

            if r.get("change_count", 0) > 0:
                reasoning_parts.append(f"Has {r['change_count']} recent change(s)")
            if r.get("incident_count", 0) > 0:
                reasoning_parts.append(f"Has {r['incident_count']} historical incident(s)")
            if r.get("depth", 0) == 1:
                reasoning_parts.append("Direct dependency")
            if ci_dict.get("criticality") == "critical":
                reasoning_parts.append("Critical system")

            candidates.append(RootCauseCandidate(
                ci=ci_dict,
                confidence_score=r.get("confidence", 0),
                path_to_incident=r.get("path", []),
                incident_history_count=r.get("incident_count", 0),
                reasoning="; ".join(reasoning_parts) or "Dependency chain",
            ))

        return candidates

    # ==================== Orphan/Zombie Detection ====================

    def find_orphaned_cis(self) -> list[dict[str, Any]]:
        """
        Find CIs with no incoming or outgoing relationships.
        These may be unused or improperly configured.
        """
        query = """
        MATCH (ci:ConfigurationItem)
        WHERE NOT (ci)-[:DEPENDS_ON]-()
          AND NOT (ci)<-[:DEPENDS_ON]-()
          AND NOT (ci)-[:HOSTS]-()
          AND NOT (ci)<-[:HOSTS]-()
          AND NOT (ci)-[:PROVIDES]-()
          AND ci.status = 'active'
        RETURN ci
        ORDER BY ci.name
        """

        results = self.conn.execute_query(query)
        return [dict(r["ci"]) for r in results]

    def find_zombie_services(
        self,
        incident_threshold: int = 0,
        change_threshold: int = 0,
    ) -> list[dict[str, Any]]:
        """
        Find services with no recent activity (no incidents, no changes).
        These may be unused or candidates for decommissioning.
        """
        query = """
        MATCH (ci:ConfigurationItem)
        WHERE ci.status = 'active'

        // Count incidents in last 90 days (simplified - would use date in production)
        OPTIONAL MATCH (i:Incident)-[:IMPACTS]->(ci)
        WITH ci, count(i) as incident_count

        // Count changes in last 90 days
        OPTIONAL MATCH (c:Change)-[:CHANGES]->(ci)
        WITH ci, incident_count, count(c) as change_count

        WHERE incident_count <= $incident_threshold
          AND change_count <= $change_threshold

        RETURN ci, incident_count, change_count
        ORDER BY incident_count ASC, change_count ASC
        """

        results = self.conn.execute_query(query, {
            "incident_threshold": incident_threshold,
            "change_threshold": change_threshold,
        })

        return [{
            **dict(r["ci"]),
            "incident_count": r["incident_count"],
            "change_count": r["change_count"],
        } for r in results]

    # ==================== Risk Scoring ====================

    def calculate_change_risk_score(
        self,
        ci_id: str,
    ) -> dict[str, Any]:
        """
        Calculate risk score for a change affecting a CI.
        Factors:
        - CI criticality
        - Number of dependent services
        - Historical incident rate
        - Dependency depth
        """
        query = """
        MATCH (ci:ConfigurationItem {id: $ci_id})

        // Get criticality factor
        WITH ci,
             CASE ci.criticality
                 WHEN 'critical' THEN 1.0
                 WHEN 'high' THEN 0.75
                 WHEN 'medium' THEN 0.5
                 ELSE 0.25
             END as criticality_score

        // Count dependent CIs
        OPTIONAL MATCH (dependent:ConfigurationItem)-[:DEPENDS_ON*1..3]->(ci)
        WITH ci, criticality_score, count(DISTINCT dependent) as dependent_count

        // Count dependent services specifically
        OPTIONAL MATCH (svc:Service)-[:DEPENDS_ON*1..5]->(ci)
        WITH ci, criticality_score, dependent_count, count(DISTINCT svc) as service_count

        // Count historical incidents
        OPTIONAL MATCH (i:Incident)-[:IMPACTS|CAUSED_BY]->(ci)
        WITH ci, criticality_score, dependent_count, service_count, count(i) as incident_count

        // Calculate risk score (0-100)
        WITH ci, criticality_score, dependent_count, service_count, incident_count,
             (criticality_score * 30) +
             (CASE WHEN dependent_count > 10 THEN 25 WHEN dependent_count > 5 THEN 15 WHEN dependent_count > 0 THEN 10 ELSE 0 END) +
             (CASE WHEN service_count > 5 THEN 25 WHEN service_count > 2 THEN 15 WHEN service_count > 0 THEN 10 ELSE 0 END) +
             (CASE WHEN incident_count > 5 THEN 20 WHEN incident_count > 2 THEN 10 WHEN incident_count > 0 THEN 5 ELSE 0 END)
             as risk_score

        RETURN {
            ci_id: ci.id,
            ci_name: ci.name,
            criticality: ci.criticality,
            risk_score: risk_score,
            risk_level: CASE
                WHEN risk_score >= 70 THEN 'critical'
                WHEN risk_score >= 50 THEN 'high'
                WHEN risk_score >= 30 THEN 'medium'
                ELSE 'low'
            END,
            factors: {
                criticality_score: criticality_score,
                dependent_count: dependent_count,
                service_count: service_count,
                incident_count: incident_count
            }
        } as result
        """

        results = self.conn.execute_query(query, {"ci_id": ci_id})
        return results[0]["result"] if results else {}

    # ==================== Service Dependency Mapping ====================

    def get_service_dependency_tree(
        self,
        service_name: str,
        max_depth: int = 5,
    ) -> dict[str, Any]:
        """Get complete dependency tree for a service."""
        query = """
        MATCH (svc:Service {name: $service_name})

        // Get all dependencies recursively
        OPTIONAL MATCH path = (svc)-[:DEPENDS_ON|HOSTS|PROVIDES*1..5]->(dep)

        WITH svc, collect({
            node: dep,
            depth: length(path),
            relationship: [r in relationships(path) | type(r)]
        }) as dependencies

        RETURN {
            service: {
                id: svc.id,
                name: svc.name,
                criticality: svc.criticality
            },
            dependencies: [d in dependencies WHERE d.node IS NOT NULL | {
                id: d.node.id,
                name: d.node.name,
                type: d.node.type,
                criticality: d.node.criticality,
                depth: d.depth,
                path: d.relationship
            }],
            total_dependency_count: size([d in dependencies WHERE d.node IS NOT NULL])
        } as result
        """

        results = self.conn.execute_query(query, {"service_name": service_name})
        return results[0]["result"] if results else {}

    def get_critical_path_analysis(self) -> list[dict[str, Any]]:
        """
        Identify CIs that are on critical paths.
        These are CIs that many services depend on.
        """
        query = """
        MATCH (ci:ConfigurationItem)
        WHERE ci.status = 'active'

        // Count how many services depend on this CI
        OPTIONAL MATCH (svc:Service)-[:DEPENDS_ON*1..5]->(ci)
        WITH ci, count(DISTINCT svc) as service_dependency_count

        // Count total dependents
        OPTIONAL MATCH (dep:ConfigurationItem)-[:DEPENDS_ON*1..3]->(ci)
        WITH ci, service_dependency_count, count(DISTINCT dep) as total_dependents

        WHERE service_dependency_count > 0 OR total_dependents > 2

        RETURN {
            id: ci.id,
            name: ci.name,
            type: ci.type,
            criticality: ci.criticality,
            service_dependency_count: service_dependency_count,
            total_dependents: total_dependents,
            is_critical_path: service_dependency_count > 2 OR ci.criticality = 'critical'
        } as ci

        ORDER BY service_dependency_count DESC, total_dependents DESC
        LIMIT 50
        """

        results = self.conn.execute_query(query)
        return [r["ci"] for r in results]
