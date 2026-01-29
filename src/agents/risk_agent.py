"""Risk assessment agent for change management."""

from typing import Any, Optional

from .base import BaseAgent, ToolDefinition
from src.graph import GraphAnalytics
from src.rag import RAGEngine
from src.database import get_session
from src.database.repositories import ChangeRepository, CIRepository


class RiskAgent(BaseAgent):
    """
    Agent specialized in change risk assessment.

    Capabilities:
    - Calculate risk scores for CIs
    - Analyze blast radius
    - Review historical change success rates
    - Search for related past incidents
    - Generate risk assessment reports
    """

    def __init__(self, max_iterations: int = 10):
        super().__init__(name="RiskAgent", max_iterations=max_iterations)
        self.graph_analytics = GraphAnalytics()
        self.rag_engine = RAGEngine()
        self._tools = self._initialize_tools()

    def _initialize_tools(self) -> dict[str, ToolDefinition]:
        """Initialize available tools."""
        return {
            "calculate_risk_score": ToolDefinition(
                name="calculate_risk_score",
                description="Calculate risk score for a CI based on dependencies and history",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {
                            "type": "string",
                            "description": "ID of the CI to assess",
                        },
                    },
                    "required": ["ci_id"],
                },
                handler=self._calculate_risk_score,
            ),
            "analyze_blast_radius": ToolDefinition(
                name="analyze_blast_radius",
                description="Analyze potential impact if the CI fails",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {
                            "type": "string",
                            "description": "ID of the CI",
                        },
                    },
                    "required": ["ci_id"],
                },
                handler=self._analyze_blast_radius,
            ),
            "get_change_history": ToolDefinition(
                name="get_change_history",
                description="Get historical changes for a CI",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {
                            "type": "string",
                            "description": "ID of the CI",
                        },
                    },
                    "required": ["ci_id"],
                },
                handler=self._get_change_history,
            ),
            "search_related_incidents": ToolDefinition(
                name="search_related_incidents",
                description="Search for incidents related to the change",
                parameters={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Description of the change",
                        },
                    },
                    "required": ["query"],
                },
                handler=self._search_related_incidents,
            ),
            "get_critical_dependencies": ToolDefinition(
                name="get_critical_dependencies",
                description="Get critical CIs that depend on this CI",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {
                            "type": "string",
                            "description": "ID of the CI",
                        },
                    },
                    "required": ["ci_id"],
                },
                handler=self._get_critical_dependencies,
            ),
        }

    def get_available_tools(self) -> list[dict[str, Any]]:
        return [tool.to_dict() for tool in self._tools.values()]

    def _calculate_risk_score(self, ci_id: str) -> dict[str, Any]:
        """Calculate risk score for a CI."""
        result = self.graph_analytics.calculate_change_risk_score(ci_id)
        return result if result else {"error": "Could not calculate risk score"}

    def _analyze_blast_radius(self, ci_id: str) -> dict[str, Any]:
        """Analyze blast radius."""
        result = self.graph_analytics.calculate_blast_radius(ci_id)
        return {
            "source_ci": result.source_ci.get("name") if result.source_ci else None,
            "total_affected": result.total_impact_count,
            "critical_affected": result.critical_impact_count,
            "affected_services": [s.get("name") for s in result.affected_services],
            "max_depth": result.max_depth,
            "affected_cis": [
                {"name": ci.get("name"), "type": ci.get("type")}
                for ci in result.affected_cis[:10]
            ],
        }

    def _get_change_history(self, ci_id: str) -> dict[str, Any]:
        """Get change history for a CI."""
        with get_session() as session:
            repo = ChangeRepository(session)
            changes = repo.get_changes_for_ci(ci_id)

            successful = sum(1 for c in changes if c.success is True)
            failed = sum(1 for c in changes if c.success is False)
            pending = sum(1 for c in changes if c.success is None)

            return {
                "total_changes": len(changes),
                "successful": successful,
                "failed": failed,
                "pending": pending,
                "success_rate": successful / len(changes) if changes else 1.0,
                "recent_changes": [
                    {
                        "number": c.change_number,
                        "title": c.title,
                        "type": str(c.change_type),
                        "risk_level": str(c.risk_level),
                        "success": c.success,
                    }
                    for c in changes[:5]
                ],
            }

    def _search_related_incidents(self, query: str) -> dict[str, Any]:
        """Search for related incidents."""
        results = self.rag_engine.vector_retriever.search_incidents(query, top_k=5)
        return {
            "incidents": [
                {
                    "number": r.metadata.get("incident_number"),
                    "title": r.metadata.get("title"),
                    "severity": r.metadata.get("severity"),
                    "root_cause": r.metadata.get("root_cause_summary"),
                }
                for r in results
            ],
        }

    def _get_critical_dependencies(self, ci_id: str) -> dict[str, Any]:
        """Get critical dependencies."""
        result = self.graph_analytics.calculate_blast_radius(ci_id)
        critical_cis = [
            ci for ci in result.affected_cis
            if ci.get("criticality") in ("critical", "high")
        ]
        return {
            "critical_dependents": [
                {
                    "name": ci.get("name"),
                    "type": ci.get("type"),
                    "criticality": ci.get("criticality"),
                }
                for ci in critical_cis[:10]
            ],
            "total_critical": len(critical_cis),
        }

    def think(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        """Determine next action."""
        observations = context.get("accumulated_observations", [])
        step_count = len(observations)
        ci_ids = context.get("ci_ids", [])

        if step_count == 0 and ci_ids:
            return {
                "action": "calculate_risk_score",
                "action_input": {"ci_id": ci_ids[0]},
                "reasoning": "Starting with risk score calculation for affected CI",
            }
        elif step_count == 1 and ci_ids:
            return {
                "action": "analyze_blast_radius",
                "action_input": {"ci_id": ci_ids[0]},
                "reasoning": "Analyzing potential impact of the change",
            }
        elif step_count == 2 and ci_ids:
            return {
                "action": "get_change_history",
                "action_input": {"ci_id": ci_ids[0]},
                "reasoning": "Reviewing historical change success rate",
            }
        elif step_count == 3:
            return {
                "action": "search_related_incidents",
                "action_input": {"query": task},
                "reasoning": "Searching for incidents related to this type of change",
            }
        else:
            return {
                "action": "finish",
                "action_input": {},
                "reasoning": "Sufficient information gathered for risk assessment",
            }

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
        task = context.get("task", "Unknown change")

        report = [
            "## Change Risk Assessment Report",
            f"\n**Change Description:** {task}\n",
        ]

        overall_risk = "MEDIUM"  # Default
        risk_factors = []

        for obs in observations:
            action = obs.get("action", "")
            data = obs.get("observation", {})

            if action == "calculate_risk_score":
                risk_level = data.get("risk_level", "unknown")
                risk_score = data.get("risk_score", 0)
                overall_risk = risk_level.upper()

                report.append("\n### Risk Score Analysis")
                report.append(f"- **Risk Level:** {risk_level.upper()}")
                report.append(f"- **Risk Score:** {risk_score:.1f}/100")

                factors = data.get("factors", {})
                if factors:
                    report.append(f"- Criticality Factor: {factors.get('criticality_score', 0):.2f}")
                    report.append(f"- Dependent CIs: {factors.get('dependent_count', 0)}")
                    report.append(f"- Dependent Services: {factors.get('service_count', 0)}")
                    report.append(f"- Historical Incidents: {factors.get('incident_count', 0)}")

            elif action == "analyze_blast_radius":
                report.append("\n### Blast Radius Analysis")
                report.append(f"- Total Affected CIs: {data.get('total_affected', 0)}")
                report.append(f"- Critical CIs Affected: {data.get('critical_affected', 0)}")
                services = data.get("affected_services", [])
                if services:
                    report.append(f"- Affected Services: {', '.join(services)}")
                    risk_factors.append(f"{len(services)} services could be impacted")

            elif action == "get_change_history":
                report.append("\n### Historical Change Performance")
                success_rate = data.get("success_rate", 1.0)
                report.append(f"- Total Past Changes: {data.get('total_changes', 0)}")
                report.append(f"- Success Rate: {success_rate:.1%}")
                if success_rate < 0.9:
                    risk_factors.append(f"Low historical success rate ({success_rate:.1%})")

            elif action == "search_related_incidents":
                incidents = data.get("incidents", [])
                if incidents:
                    report.append("\n### Related Historical Incidents")
                    for inc in incidents[:3]:
                        report.append(f"- {inc.get('number')}: {inc.get('title')}")
                    risk_factors.append(f"{len(incidents)} related incidents found")

        # Add summary
        report.append("\n### Summary")
        report.append(f"**Overall Risk Level: {overall_risk}**")
        if risk_factors:
            report.append("\n**Key Risk Factors:**")
            for factor in risk_factors:
                report.append(f"- {factor}")

        # Add recommendation
        report.append("\n### Recommendation")
        if overall_risk in ("CRITICAL", "HIGH"):
            report.append("⚠️ This change requires additional review and approval from senior stakeholders.")
            report.append("Consider scheduling during a maintenance window with rollback plan ready.")
        elif overall_risk == "MEDIUM":
            report.append("✓ Standard approval process recommended.")
            report.append("Ensure rollback plan is documented and tested.")
        else:
            report.append("✓ Low risk change. Standard deployment process can proceed.")

        return "\n".join(report)
