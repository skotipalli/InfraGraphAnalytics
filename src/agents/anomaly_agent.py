"""Anomaly detection agent for configuration drift and abnormal changes."""

from typing import Any, Optional

from .base import BaseAgent, ToolDefinition
from src.graph import GraphAnalytics, get_neo4j_connection


class AnomalyAgent(BaseAgent):
    """
    Agent specialized in detecting anomalies and configuration drift.

    Capabilities:
    - Detect orphaned CIs (no relationships)
    - Find zombie services (inactive but running)
    - Compare graph snapshots for drift
    - Identify unusual relationship patterns
    """

    def __init__(self, max_iterations: int = 10):
        super().__init__(name="AnomalyAgent", max_iterations=max_iterations)
        self.graph_analytics = GraphAnalytics()
        self.conn = get_neo4j_connection()
        self._tools = self._initialize_tools()

    def _initialize_tools(self) -> dict[str, ToolDefinition]:
        return {
            "find_orphaned_cis": ToolDefinition(
                name="find_orphaned_cis",
                description="Find CIs with no relationships",
                parameters={"type": "object", "properties": {}},
                handler=self._find_orphaned_cis,
            ),
            "find_zombie_services": ToolDefinition(
                name="find_zombie_services",
                description="Find services with no recent activity",
                parameters={"type": "object", "properties": {}},
                handler=self._find_zombie_services,
            ),
            "detect_graph_drift": ToolDefinition(
                name="detect_graph_drift",
                description="Compare current graph to baseline snapshot",
                parameters={
                    "type": "object",
                    "properties": {
                        "baseline_name": {"type": "string"},
                    },
                    "required": ["baseline_name"],
                },
                handler=self._detect_graph_drift,
            ),
            "find_critical_path_cis": ToolDefinition(
                name="find_critical_path_cis",
                description="Find CIs on critical dependency paths",
                parameters={"type": "object", "properties": {}},
                handler=self._find_critical_path_cis,
            ),
            "get_relationship_summary": ToolDefinition(
                name="get_relationship_summary",
                description="Get summary of all relationships in the graph",
                parameters={"type": "object", "properties": {}},
                handler=self._get_relationship_summary,
            ),
        }

    def get_available_tools(self) -> list[dict[str, Any]]:
        return [tool.to_dict() for tool in self._tools.values()]

    def _find_orphaned_cis(self) -> dict[str, Any]:
        orphans = self.graph_analytics.find_orphaned_cis()
        return {
            "count": len(orphans),
            "orphaned_cis": [
                {"name": ci.get("name"), "type": ci.get("type")}
                for ci in orphans[:20]
            ],
        }

    def _find_zombie_services(self) -> dict[str, Any]:
        zombies = self.graph_analytics.find_zombie_services()
        return {
            "count": len(zombies),
            "zombie_services": [
                {
                    "name": ci.get("name"),
                    "type": ci.get("type"),
                    "incident_count": ci.get("incident_count", 0),
                    "change_count": ci.get("change_count", 0),
                }
                for ci in zombies[:20]
            ],
        }

    def _detect_graph_drift(self, baseline_name: str) -> dict[str, Any]:
        # First check if we need to create a baseline
        query = "MATCH (s:GraphSnapshot {name: $name}) RETURN s"
        result = self.conn.execute_query(query, {"name": baseline_name})

        if not result:
            return {
                "error": f"Baseline snapshot '{baseline_name}' not found",
                "hint": "Create a snapshot first using the graph sync pipeline",
            }

        # Import here to avoid circular dependency
        from src.ingestion import GraphSyncPipeline
        pipeline = GraphSyncPipeline()
        drift = pipeline.detect_drift(baseline_name)
        return drift

    def _find_critical_path_cis(self) -> dict[str, Any]:
        critical_cis = self.graph_analytics.get_critical_path_analysis()
        return {
            "count": len(critical_cis),
            "critical_cis": critical_cis[:20],
        }

    def _get_relationship_summary(self) -> dict[str, Any]:
        # Import graph operations
        from src.graph import GraphOperations
        ops = GraphOperations()

        node_counts = ops.get_node_counts()
        rel_counts = ops.get_relationship_counts()

        return {
            "node_counts": node_counts,
            "relationship_counts": rel_counts,
            "total_nodes": sum(node_counts.values()),
            "total_relationships": sum(rel_counts.values()),
        }

    def think(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        observations = context.get("accumulated_observations", [])
        step_count = len(observations)

        if step_count == 0:
            return {
                "action": "get_relationship_summary",
                "action_input": {},
                "reasoning": "Getting overview of graph structure",
            }
        elif step_count == 1:
            return {
                "action": "find_orphaned_cis",
                "action_input": {},
                "reasoning": "Finding CIs with no relationships (potential misconfigurations)",
            }
        elif step_count == 2:
            return {
                "action": "find_zombie_services",
                "action_input": {},
                "reasoning": "Finding services with no recent activity",
            }
        elif step_count == 3:
            return {
                "action": "find_critical_path_cis",
                "action_input": {},
                "reasoning": "Identifying CIs on critical paths that need attention",
            }
        else:
            return {"action": "finish", "action_input": {}, "reasoning": "Analysis complete"}

    def execute_action(self, action: str, action_input: dict[str, Any]) -> dict[str, Any]:
        if action in self._tools:
            return self._tools[action].execute(**action_input)
        elif action == "finish":
            return {"status": "finished"}
        return {"error": f"Unknown action: {action}"}

    def should_finish(self, context: dict[str, Any]) -> bool:
        return len(context.get("accumulated_observations", [])) >= 4

    def format_final_answer(self, context: dict[str, Any]) -> str:
        observations = context.get("accumulated_observations", [])

        report = ["## Infrastructure Anomaly Report\n"]
        anomaly_count = 0

        for obs in observations:
            action = obs.get("action", "")
            data = obs.get("observation", {})

            if action == "get_relationship_summary":
                report.append("### Graph Overview")
                report.append(f"- Total Nodes: {data.get('total_nodes', 0)}")
                report.append(f"- Total Relationships: {data.get('total_relationships', 0)}")

                node_counts = data.get("node_counts", {})
                if node_counts:
                    report.append("\n**Node Types:**")
                    for node_type, count in sorted(node_counts.items(), key=lambda x: -x[1]):
                        report.append(f"  - {node_type}: {count}")

            elif action == "find_orphaned_cis":
                orphan_count = data.get("count", 0)
                anomaly_count += orphan_count
                report.append(f"\n### Orphaned CIs: {orphan_count}")
                if orphan_count > 0:
                    report.append("**Warning:** These CIs have no relationships and may be misconfigured:")
                    for ci in data.get("orphaned_cis", [])[:10]:
                        report.append(f"  - {ci.get('name')} ({ci.get('type')})")

            elif action == "find_zombie_services":
                zombie_count = data.get("count", 0)
                anomaly_count += zombie_count
                report.append(f"\n### Inactive Services: {zombie_count}")
                if zombie_count > 0:
                    report.append("**Advisory:** These services show no recent activity:")
                    for svc in data.get("zombie_services", [])[:10]:
                        report.append(
                            f"  - {svc.get('name')}: "
                            f"{svc.get('incident_count', 0)} incidents, "
                            f"{svc.get('change_count', 0)} changes"
                        )

            elif action == "find_critical_path_cis":
                report.append("\n### Critical Path Components")
                critical = data.get("critical_cis", [])
                if critical:
                    report.append("These CIs are on critical dependency paths:")
                    for ci in critical[:10]:
                        report.append(
                            f"  - **{ci.get('name')}** ({ci.get('type')}): "
                            f"{ci.get('service_dependency_count', 0)} services depend on this"
                        )

        # Summary
        report.append(f"\n### Summary")
        if anomaly_count > 0:
            report.append(f"⚠️ Found {anomaly_count} potential anomalies requiring attention.")
        else:
            report.append("✓ No significant anomalies detected.")

        return "\n".join(report)
