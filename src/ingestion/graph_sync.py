"""Sync data from PostgreSQL to Neo4j graph database."""

from typing import Any
from datetime import datetime

from sqlalchemy.orm import Session

from src.database import get_session
from src.models import (
    ConfigurationItem,
    CIRelationship,
    Incident,
    IncidentCILink,
    Change,
    ChangeCILink,
)
from src.graph import get_neo4j_connection, GraphOperations


class GraphSyncPipeline:
    """Pipeline to sync PostgreSQL data to Neo4j."""

    def __init__(self):
        self.graph_ops = GraphOperations()
        self.conn = get_neo4j_connection()

    def sync_configuration_items(self, session: Session) -> int:
        """Sync all configuration items to Neo4j."""
        cis = session.query(ConfigurationItem).all()
        count = 0

        for ci in cis:
            self.graph_ops.create_ci_node(
                ci_id=str(ci.id),
                name=ci.name,
                ci_type=ci.ci_type.value if hasattr(ci.ci_type, 'value') else str(ci.ci_type),
                criticality=ci.criticality.value if hasattr(ci.criticality, 'value') else str(ci.criticality),
                status=ci.status.value if hasattr(ci.status, 'value') else str(ci.status),
                properties={
                    "description": ci.description,
                    "owner": ci.owner,
                    "team": ci.team,
                    "environment": ci.environment,
                    "location": ci.location,
                },
            )
            count += 1

        return count

    def sync_ci_relationships(self, session: Session) -> int:
        """Sync CI relationships to Neo4j."""
        relationships = session.query(CIRelationship).all()
        count = 0

        for rel in relationships:
            self.graph_ops.create_relationship(
                source_id=str(rel.source_ci_id),
                target_id=str(rel.target_ci_id),
                relationship_type=rel.relationship_type.value if hasattr(rel.relationship_type, 'value') else str(rel.relationship_type),
            )
            count += 1

        return count

    def sync_incidents(self, session: Session) -> int:
        """Sync incidents to Neo4j with CI links."""
        incidents = session.query(Incident).all()
        count = 0

        for incident in incidents:
            # Create incident node
            self.graph_ops.create_incident_node(
                incident_id=str(incident.id),
                incident_number=incident.incident_number,
                title=incident.title,
                severity=incident.severity.value if hasattr(incident.severity, 'value') else str(incident.severity),
                status=incident.status.value if hasattr(incident.status, 'value') else str(incident.status),
                properties={
                    "reported_at": incident.reported_at.isoformat() if incident.reported_at else None,
                    "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
                },
            )
            count += 1

            # Create links to affected CIs
            for link in incident.affected_cis:
                impact_type = "CAUSED_BY" if link.impact_type == "caused_by" else "IMPACTS"
                self.graph_ops.link_incident_to_ci(
                    incident_id=str(incident.id),
                    ci_id=str(link.ci_id),
                    impact_type=impact_type,
                )

        return count

    def sync_changes(self, session: Session) -> int:
        """Sync changes to Neo4j with CI links."""
        changes = session.query(Change).all()
        count = 0

        for change in changes:
            self.graph_ops.create_change_node(
                change_id=str(change.id),
                change_number=change.change_number,
                title=change.title,
                change_type=change.change_type.value if hasattr(change.change_type, 'value') else str(change.change_type),
                risk_level=change.risk_level.value if hasattr(change.risk_level, 'value') else str(change.risk_level),
                status=change.status.value if hasattr(change.status, 'value') else str(change.status),
                properties={
                    "risk_score": change.risk_score,
                    "scheduled_start": change.scheduled_start.isoformat() if change.scheduled_start else None,
                },
            )
            count += 1

            # Create links to affected CIs
            for link in change.affected_cis:
                self.graph_ops.link_change_to_ci(
                    change_id=str(change.id),
                    ci_id=str(link.ci_id),
                )

        return count

    def create_graph_snapshot(self, snapshot_name: str | None = None) -> dict[str, Any]:
        """
        Create a named snapshot of the current graph state.
        Used for drift detection and historical comparison.
        """
        if snapshot_name is None:
            snapshot_name = f"snapshot_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        # Create snapshot node with current graph statistics
        query = """
        // Count current nodes and relationships
        MATCH (ci:ConfigurationItem)
        WITH count(ci) as ci_count
        MATCH ()-[r]->()
        WITH ci_count, count(r) as rel_count

        // Create snapshot node
        CREATE (s:GraphSnapshot {
            name: $name,
            created_at: datetime(),
            ci_count: ci_count,
            relationship_count: rel_count
        })

        RETURN s
        """

        result = self.conn.execute_query(query, {"name": snapshot_name})
        return {
            "snapshot_name": snapshot_name,
            "created": True,
            "data": result[0] if result else None,
        }

    def detect_drift(self, baseline_snapshot: str) -> dict[str, Any]:
        """
        Compare current graph state to a baseline snapshot.
        Returns differences in nodes and relationships.
        """
        query = """
        // Get baseline snapshot
        MATCH (baseline:GraphSnapshot {name: $baseline_name})

        // Get current counts
        MATCH (ci:ConfigurationItem)
        WITH baseline, count(ci) as current_ci_count
        MATCH ()-[r]->()
        WITH baseline, current_ci_count, count(r) as current_rel_count

        RETURN {
            baseline_name: baseline.name,
            baseline_ci_count: baseline.ci_count,
            baseline_rel_count: baseline.relationship_count,
            current_ci_count: current_ci_count,
            current_rel_count: current_rel_count,
            ci_drift: current_ci_count - baseline.ci_count,
            rel_drift: current_rel_count - baseline.relationship_count
        } as drift
        """

        result = self.conn.execute_query(query, {"baseline_name": baseline_snapshot})
        return result[0]["drift"] if result else {}

    def full_sync(self) -> dict[str, int]:
        """Perform full sync from PostgreSQL to Neo4j."""
        with get_session() as session:
            counts = {
                "configuration_items": self.sync_configuration_items(session),
                "ci_relationships": self.sync_ci_relationships(session),
                "incidents": self.sync_incidents(session),
                "changes": self.sync_changes(session),
            }

        return counts

    def clear_graph(self) -> dict[str, Any]:
        """Clear all data from the graph (use with caution)."""
        return self.graph_ops.delete_all_nodes()
