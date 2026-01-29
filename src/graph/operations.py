"""Graph database CRUD operations."""

from typing import Any, Optional
from uuid import UUID

from .connection import get_neo4j_connection


class GraphOperations:
    """CRUD operations for Neo4j graph database."""

    def __init__(self):
        self.conn = get_neo4j_connection()

    # ==================== Configuration Items ====================

    def create_ci_node(
        self,
        ci_id: str,
        name: str,
        ci_type: str,
        criticality: str,
        status: str = "active",
        properties: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create a ConfigurationItem node."""
        query = """
        MERGE (ci:ConfigurationItem {id: $id})
        SET ci.name = $name,
            ci.type = $ci_type,
            ci.criticality = $criticality,
            ci.status = $status,
            ci.updated_at = datetime()
        """

        # Add additional label based on type
        label_map = {
            "server": "Server",
            "virtual_machine": "Server",
            "application": "Application",
            "service": "Service",
            "database": "Database",
            "load_balancer": "LoadBalancer",
            "network_device": "NetworkDevice",
            "kubernetes_cluster": "KubernetesCluster",
        }

        additional_label = label_map.get(ci_type)
        if additional_label:
            query += f"\nSET ci:{additional_label}"

        if properties:
            for key, value in properties.items():
                if key not in ["id", "name", "type", "criticality", "status"]:
                    query += f"\nSET ci.{key} = ${key}"

        query += "\nRETURN ci"

        params = {
            "id": ci_id,
            "name": name,
            "ci_type": ci_type,
            "criticality": criticality,
            "status": status,
            **(properties or {}),
        }

        return self.conn.execute_query(query, params)

    def create_relationship(
        self,
        source_id: str,
        target_id: str,
        relationship_type: str,
        properties: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create a relationship between two CI nodes."""
        rel_type = relationship_type.upper().replace(" ", "_")

        query = f"""
        MATCH (source:ConfigurationItem {{id: $source_id}})
        MATCH (target:ConfigurationItem {{id: $target_id}})
        MERGE (source)-[r:{rel_type}]->(target)
        SET r.created_at = datetime()
        """

        if properties:
            for key, value in properties.items():
                query += f"\nSET r.{key} = ${key}"

        query += "\nRETURN source.name as source, type(r) as relationship, target.name as target"

        params = {
            "source_id": source_id,
            "target_id": target_id,
            **(properties or {}),
        }

        return self.conn.execute_query(query, params)

    def get_ci_by_id(self, ci_id: str) -> Optional[dict[str, Any]]:
        """Get a CI node by ID."""
        query = """
        MATCH (ci:ConfigurationItem {id: $id})
        RETURN ci
        """
        results = self.conn.execute_query(query, {"id": ci_id})
        return results[0]["ci"] if results else None

    def get_ci_by_name(self, name: str) -> Optional[dict[str, Any]]:
        """Get a CI node by name."""
        query = """
        MATCH (ci:ConfigurationItem {name: $name})
        RETURN ci
        """
        results = self.conn.execute_query(query, {"name": name})
        return results[0]["ci"] if results else None

    def get_all_cis(
        self,
        ci_type: Optional[str] = None,
        criticality: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Get all CI nodes with optional filters."""
        conditions = []
        params = {"limit": limit}

        if ci_type:
            conditions.append("ci.type = $ci_type")
            params["ci_type"] = ci_type
        if criticality:
            conditions.append("ci.criticality = $criticality")
            params["criticality"] = criticality

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = f"""
        MATCH (ci:ConfigurationItem)
        {where_clause}
        RETURN ci
        ORDER BY ci.name
        LIMIT $limit
        """

        return self.conn.execute_query(query, params)

    # ==================== Incidents ====================

    def create_incident_node(
        self,
        incident_id: str,
        incident_number: str,
        title: str,
        severity: str,
        status: str,
        properties: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create an Incident node."""
        query = """
        MERGE (i:Incident {id: $id})
        SET i.incident_number = $incident_number,
            i.title = $title,
            i.severity = $severity,
            i.status = $status,
            i.updated_at = datetime()
        """

        if properties:
            for key, value in properties.items():
                if key not in ["id", "incident_number", "title", "severity", "status"]:
                    query += f"\nSET i.{key} = ${key}"

        query += "\nRETURN i"

        params = {
            "id": incident_id,
            "incident_number": incident_number,
            "title": title,
            "severity": severity,
            "status": status,
            **(properties or {}),
        }

        return self.conn.execute_query(query, params)

    def link_incident_to_ci(
        self,
        incident_id: str,
        ci_id: str,
        impact_type: str = "IMPACTS",
    ) -> dict[str, Any]:
        """Link an incident to a CI."""
        query = f"""
        MATCH (i:Incident {{id: $incident_id}})
        MATCH (ci:ConfigurationItem {{id: $ci_id}})
        MERGE (i)-[r:{impact_type.upper()}]->(ci)
        SET r.created_at = datetime()
        RETURN i.incident_number as incident, type(r) as relationship, ci.name as ci
        """

        return self.conn.execute_query(query, {
            "incident_id": incident_id,
            "ci_id": ci_id,
        })

    # ==================== Changes ====================

    def create_change_node(
        self,
        change_id: str,
        change_number: str,
        title: str,
        change_type: str,
        risk_level: str,
        status: str,
        properties: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create a Change node."""
        query = """
        MERGE (c:Change {id: $id})
        SET c.change_number = $change_number,
            c.title = $title,
            c.change_type = $change_type,
            c.risk_level = $risk_level,
            c.status = $status,
            c.updated_at = datetime()
        """

        if properties:
            for key, value in properties.items():
                if key not in ["id", "change_number", "title", "change_type", "risk_level", "status"]:
                    query += f"\nSET c.{key} = ${key}"

        query += "\nRETURN c"

        params = {
            "id": change_id,
            "change_number": change_number,
            "title": title,
            "change_type": change_type,
            "risk_level": risk_level,
            "status": status,
            **(properties or {}),
        }

        return self.conn.execute_query(query, params)

    def link_change_to_ci(
        self,
        change_id: str,
        ci_id: str,
    ) -> dict[str, Any]:
        """Link a change to a CI."""
        query = """
        MATCH (c:Change {id: $change_id})
        MATCH (ci:ConfigurationItem {id: $ci_id})
        MERGE (c)-[r:CHANGES]->(ci)
        SET r.created_at = datetime()
        RETURN c.change_number as change, ci.name as ci
        """

        return self.conn.execute_query(query, {
            "change_id": change_id,
            "ci_id": ci_id,
        })

    # ==================== Bulk Operations ====================

    def delete_all_nodes(self) -> dict[str, Any]:
        """Delete all nodes and relationships (use with caution)."""
        query = "MATCH (n) DETACH DELETE n"
        return self.conn.execute_write(query)

    def get_node_counts(self) -> dict[str, int]:
        """Get count of nodes by label."""
        query = """
        CALL db.labels() YIELD label
        CALL apoc.cypher.run('MATCH (n:`' + label + '`) RETURN count(n) as count', {}) YIELD value
        RETURN label, value.count as count
        """
        # Fallback without APOC
        simple_query = """
        MATCH (n)
        WITH labels(n) as labels
        UNWIND labels as label
        RETURN label, count(*) as count
        ORDER BY count DESC
        """
        try:
            results = self.conn.execute_query(simple_query)
            return {r["label"]: r["count"] for r in results}
        except Exception:
            return {}

    def get_relationship_counts(self) -> dict[str, int]:
        """Get count of relationships by type."""
        query = """
        MATCH ()-[r]->()
        RETURN type(r) as type, count(r) as count
        ORDER BY count DESC
        """
        results = self.conn.execute_query(query)
        return {r["type"]: r["count"] for r in results}
