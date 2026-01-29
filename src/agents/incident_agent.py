"""Incident analysis agent for root cause identification."""

from typing import Any, Optional

from .base import BaseAgent, ToolDefinition
from src.rag import RAGEngine
from src.graph import GraphAnalytics
from src.database import get_session
from src.database.repositories import IncidentRepository, CIRepository


class IncidentAgent(BaseAgent):
    """
    Agent specialized in incident analysis and root cause identification.

    Capabilities:
    - Search similar past incidents
    - Analyze dependency graphs for root cause
    - Retrieve resolution recommendations
    - Calculate blast radius
    - Generate analysis reports
    """

    def __init__(self, max_iterations: int = 10):
        super().__init__(name="IncidentAgent", max_iterations=max_iterations)
        self.rag_engine = RAGEngine()
        self.graph_analytics = GraphAnalytics()
        self._tools = self._initialize_tools()

    def _initialize_tools(self) -> dict[str, ToolDefinition]:
        """Initialize available tools."""
        return {
            "search_similar_incidents": ToolDefinition(
                name="search_similar_incidents",
                description="Search for similar past incidents using semantic search",
                parameters={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Description of the incident to search for",
                        },
                        "top_k": {
                            "type": "integer",
                            "description": "Number of results to return",
                            "default": 5,
                        },
                    },
                    "required": ["query"],
                },
                handler=self._search_similar_incidents,
            ),
            "find_root_cause_candidates": ToolDefinition(
                name="find_root_cause_candidates",
                description="Find potential root cause CIs using graph analysis",
                parameters={
                    "type": "object",
                    "properties": {
                        "affected_ci_id": {
                            "type": "string",
                            "description": "ID of the affected CI",
                        },
                    },
                    "required": ["affected_ci_id"],
                },
                handler=self._find_root_cause_candidates,
            ),
            "calculate_blast_radius": ToolDefinition(
                name="calculate_blast_radius",
                description="Calculate the blast radius if a CI fails",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {
                            "type": "string",
                            "description": "ID of the CI to analyze",
                        },
                    },
                    "required": ["ci_id"],
                },
                handler=self._calculate_blast_radius,
            ),
            "get_resolution_recommendations": ToolDefinition(
                name="get_resolution_recommendations",
                description="Get resolution recommendations based on similar incidents",
                parameters={
                    "type": "object",
                    "properties": {
                        "incident_description": {
                            "type": "string",
                            "description": "Description of the incident",
                        },
                    },
                    "required": ["incident_description"],
                },
                handler=self._get_resolution_recommendations,
            ),
            "get_ci_info": ToolDefinition(
                name="get_ci_info",
                description="Get information about a configuration item",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_name": {
                            "type": "string",
                            "description": "Name of the CI",
                        },
                    },
                    "required": ["ci_name"],
                },
                handler=self._get_ci_info,
            ),
            "get_incident_history": ToolDefinition(
                name="get_incident_history",
                description="Get incident history for a CI",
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
                handler=self._get_incident_history,
            ),
        }

    def get_available_tools(self) -> list[dict[str, Any]]:
        """Return list of tools available to this agent."""
        return [tool.to_dict() for tool in self._tools.values()]

    def _search_similar_incidents(self, query: str, top_k: int = 5) -> dict[str, Any]:
        """Search for similar incidents."""
        results = self.rag_engine.vector_retriever.search_incidents(query, top_k=top_k)
        return {
            "found": len(results),
            "incidents": [
                {
                    "incident_number": r.metadata.get("incident_number"),
                    "title": r.metadata.get("title"),
                    "severity": r.metadata.get("severity"),
                    "root_cause": r.metadata.get("root_cause_summary"),
                    "similarity": r.similarity,
                }
                for r in results
            ],
        }

    def _find_root_cause_candidates(self, affected_ci_id: str) -> dict[str, Any]:
        """Find root cause candidates using graph analysis."""
        candidates = self.graph_analytics.find_root_cause_candidates(affected_ci_id)
        return {
            "candidates": [
                {
                    "ci_name": c.ci.get("name"),
                    "ci_type": c.ci.get("type"),
                    "confidence": c.confidence_score,
                    "incident_history": c.incident_history_count,
                    "reasoning": c.reasoning,
                }
                for c in candidates
            ],
        }

    def _calculate_blast_radius(self, ci_id: str) -> dict[str, Any]:
        """Calculate blast radius for a CI."""
        result = self.graph_analytics.calculate_blast_radius(ci_id)
        return {
            "source_ci": result.source_ci.get("name") if result.source_ci else None,
            "total_affected": result.total_impact_count,
            "critical_affected": result.critical_impact_count,
            "affected_services": [s.get("name") for s in result.affected_services],
            "max_depth": result.max_depth,
        }

    def _get_resolution_recommendations(self, incident_description: str) -> dict[str, Any]:
        """Get resolution recommendations."""
        results = self.rag_engine.vector_retriever.search_resolutions(
            incident_description, top_k=5
        )
        return {
            "recommendations": [
                {
                    "from_incident": r.metadata.get("incident_number"),
                    "summary": r.metadata.get("resolution_summary"),
                    "steps": r.metadata.get("resolution_steps"),
                    "category": r.metadata.get("root_cause_category"),
                    "similarity": r.similarity,
                }
                for r in results
            ],
        }

    def _get_ci_info(self, ci_name: str) -> dict[str, Any]:
        """Get CI information."""
        with get_session() as session:
            repo = CIRepository(session)
            ci = repo.get_by_name(ci_name)
            if ci:
                return {
                    "id": str(ci.id),
                    "name": ci.name,
                    "type": str(ci.ci_type),
                    "criticality": str(ci.criticality),
                    "status": str(ci.status),
                    "team": ci.team,
                    "description": ci.description,
                }
            return {"error": f"CI not found: {ci_name}"}

    def _get_incident_history(self, ci_id: str) -> dict[str, Any]:
        """Get incident history for a CI."""
        with get_session() as session:
            repo = IncidentRepository(session)
            incidents = repo.get_incidents_for_ci(ci_id)
            return {
                "total_incidents": len(incidents),
                "incidents": [
                    {
                        "number": i.incident_number,
                        "title": i.title,
                        "severity": str(i.severity),
                        "status": str(i.status),
                        "reported_at": i.reported_at.isoformat() if i.reported_at else None,
                    }
                    for i in incidents[:10]  # Limit to 10 most recent
                ],
            }

    def think(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        """
        Determine the next action using a simple rule-based approach.
        In production, this would use an LLM for more sophisticated reasoning.
        """
        observations = context.get("accumulated_observations", [])
        step_count = len(observations)

        # Simple rule-based reasoning for demonstration
        if step_count == 0:
            # First step: Search for similar incidents
            return {
                "action": "search_similar_incidents",
                "action_input": {"query": task, "top_k": 5},
                "reasoning": "Starting by searching for similar past incidents to understand patterns",
            }

        elif step_count == 1:
            # Second step: Get resolution recommendations
            return {
                "action": "get_resolution_recommendations",
                "action_input": {"incident_description": task},
                "reasoning": "Retrieving resolution recommendations based on similar incidents",
            }

        elif step_count == 2:
            # Check if we have a CI ID to analyze
            ci_id = context.get("affected_ci_id")
            if ci_id:
                return {
                    "action": "find_root_cause_candidates",
                    "action_input": {"affected_ci_id": ci_id},
                    "reasoning": "Analyzing dependency graph to identify potential root causes",
                }
            else:
                return {
                    "action": "finish",
                    "action_input": {},
                    "reasoning": "No specific CI provided, completing analysis with available information",
                }

        elif step_count == 3:
            # Calculate blast radius if we have CI ID
            ci_id = context.get("affected_ci_id")
            if ci_id:
                return {
                    "action": "calculate_blast_radius",
                    "action_input": {"ci_id": ci_id},
                    "reasoning": "Calculating potential impact of the failure",
                }
            return {
                "action": "finish",
                "action_input": {},
                "reasoning": "Completing analysis",
            }

        else:
            # Finish after gathering enough information
            return {
                "action": "finish",
                "action_input": {},
                "reasoning": "Sufficient information gathered for analysis",
            }

    def execute_action(self, action: str, action_input: dict[str, Any]) -> dict[str, Any]:
        """Execute a specific action."""
        if action in self._tools:
            return self._tools[action].execute(**action_input)
        elif action == "finish":
            return {"status": "finished"}
        else:
            return {"error": f"Unknown action: {action}"}

    def should_finish(self, context: dict[str, Any]) -> bool:
        """Check if agent should finish."""
        observations = context.get("accumulated_observations", [])
        return len(observations) >= 4

    def format_final_answer(self, context: dict[str, Any]) -> str:
        """Format the final analysis report."""
        observations = context.get("accumulated_observations", [])
        task = context.get("task", "Unknown incident")

        report_parts = [
            f"## Incident Analysis Report",
            f"\n**Incident Description:** {task}\n",
        ]

        for obs in observations:
            action = obs.get("action", "")
            data = obs.get("observation", {})

            if action == "search_similar_incidents":
                report_parts.append("\n### Similar Past Incidents")
                incidents = data.get("incidents", [])
                if incidents:
                    for inc in incidents:
                        report_parts.append(
                            f"- **{inc.get('incident_number')}**: {inc.get('title')} "
                            f"(Severity: {inc.get('severity')}, Similarity: {inc.get('similarity', 0):.2f})"
                        )
                        if inc.get("root_cause"):
                            report_parts.append(f"  Root Cause: {inc.get('root_cause')}")
                else:
                    report_parts.append("No similar incidents found.")

            elif action == "get_resolution_recommendations":
                report_parts.append("\n### Resolution Recommendations")
                recs = data.get("recommendations", [])
                if recs:
                    for i, rec in enumerate(recs, 1):
                        report_parts.append(
                            f"\n**Option {i}** (from {rec.get('from_incident')})"
                        )
                        report_parts.append(f"- Summary: {rec.get('summary')}")
                        if rec.get("category"):
                            report_parts.append(f"- Category: {rec.get('category')}")
                else:
                    report_parts.append("No resolution recommendations found.")

            elif action == "find_root_cause_candidates":
                report_parts.append("\n### Potential Root Causes")
                candidates = data.get("candidates", [])
                if candidates:
                    for c in candidates:
                        report_parts.append(
                            f"- **{c.get('ci_name')}** ({c.get('ci_type')}) - "
                            f"Confidence: {c.get('confidence', 0):.2f}"
                        )
                        report_parts.append(f"  Reasoning: {c.get('reasoning')}")
                else:
                    report_parts.append("No root cause candidates identified.")

            elif action == "calculate_blast_radius":
                report_parts.append("\n### Blast Radius Analysis")
                report_parts.append(f"- Source CI: {data.get('source_ci')}")
                report_parts.append(f"- Total Affected CIs: {data.get('total_affected')}")
                report_parts.append(f"- Critical CIs Affected: {data.get('critical_affected')}")
                services = data.get("affected_services", [])
                if services:
                    report_parts.append(f"- Affected Services: {', '.join(services)}")

        return "\n".join(report_parts)
