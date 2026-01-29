"""Capacity analysis agent for predictive saturation detection."""

from typing import Any, Optional
from datetime import datetime, timedelta

from .base import BaseAgent, ToolDefinition
from src.graph import GraphAnalytics
from src.database import get_session
from src.database.repositories import MetricRepository, CIRepository


class CapacityAgent(BaseAgent):
    """
    Agent specialized in capacity and saturation analysis.

    Capabilities:
    - Analyze current resource utilization
    - Predict future capacity needs
    - Identify CIs at risk of saturation
    - Recommend scaling actions
    """

    def __init__(self, max_iterations: int = 10):
        super().__init__(name="CapacityAgent", max_iterations=max_iterations)
        self.graph_analytics = GraphAnalytics()
        self._tools = self._initialize_tools()

    def _initialize_tools(self) -> dict[str, ToolDefinition]:
        return {
            "get_current_metrics": ToolDefinition(
                name="get_current_metrics",
                description="Get current metrics for a CI",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {"type": "string", "description": "CI ID"},
                    },
                    "required": ["ci_id"],
                },
                handler=self._get_current_metrics,
            ),
            "get_metric_history": ToolDefinition(
                name="get_metric_history",
                description="Get metric history for trend analysis",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {"type": "string"},
                        "metric_name": {"type": "string"},
                        "hours": {"type": "integer", "default": 24},
                    },
                    "required": ["ci_id", "metric_name"],
                },
                handler=self._get_metric_history,
            ),
            "get_dependent_services": ToolDefinition(
                name="get_dependent_services",
                description="Get services that depend on this CI",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {"type": "string"},
                    },
                    "required": ["ci_id"],
                },
                handler=self._get_dependent_services,
            ),
            "analyze_saturation_risk": ToolDefinition(
                name="analyze_saturation_risk",
                description="Analyze risk of resource saturation",
                parameters={
                    "type": "object",
                    "properties": {
                        "ci_id": {"type": "string"},
                        "metric_name": {"type": "string"},
                        "threshold": {"type": "number", "default": 80},
                    },
                    "required": ["ci_id", "metric_name"],
                },
                handler=self._analyze_saturation_risk,
            ),
        }

    def get_available_tools(self) -> list[dict[str, Any]]:
        return [tool.to_dict() for tool in self._tools.values()]

    def _get_current_metrics(self, ci_id: str) -> dict[str, Any]:
        with get_session() as session:
            repo = MetricRepository(session)
            metrics = repo.get_latest_metrics(ci_id)
            return {
                "metrics": [
                    {
                        "name": m.metric_name,
                        "value": m.metric_value,
                        "unit": m.unit,
                        "timestamp": m.timestamp.isoformat() if m.timestamp else None,
                    }
                    for m in metrics
                ],
            }

    def _get_metric_history(
        self, ci_id: str, metric_name: str, hours: int = 24
    ) -> dict[str, Any]:
        with get_session() as session:
            repo = MetricRepository(session)
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=hours)
            metrics = repo.get_metric_history(ci_id, metric_name, start_time, end_time)

            if not metrics:
                return {"error": "No metrics found"}

            values = [m.metric_value for m in metrics]
            return {
                "metric_name": metric_name,
                "data_points": len(metrics),
                "min": min(values),
                "max": max(values),
                "avg": sum(values) / len(values),
                "latest": values[-1] if values else None,
                "trend": "increasing" if len(values) > 1 and values[-1] > values[0] else "stable",
            }

    def _get_dependent_services(self, ci_id: str) -> dict[str, Any]:
        result = self.graph_analytics.calculate_blast_radius(ci_id)
        return {
            "services": [s.get("name") for s in result.affected_services],
            "total_dependents": result.total_impact_count,
        }

    def _analyze_saturation_risk(
        self, ci_id: str, metric_name: str, threshold: float = 80
    ) -> dict[str, Any]:
        history = self._get_metric_history(ci_id, metric_name, hours=24)
        if "error" in history:
            return history

        current = history.get("latest", 0)
        avg = history.get("avg", 0)
        trend = history.get("trend", "stable")

        risk_level = "low"
        if current > threshold:
            risk_level = "critical"
        elif current > threshold * 0.9:
            risk_level = "high"
        elif current > threshold * 0.8:
            risk_level = "medium"

        return {
            "metric_name": metric_name,
            "current_value": current,
            "threshold": threshold,
            "utilization_percent": (current / threshold) * 100 if threshold > 0 else 0,
            "trend": trend,
            "risk_level": risk_level,
            "recommendation": self._get_capacity_recommendation(risk_level, trend, metric_name),
        }

    def _get_capacity_recommendation(
        self, risk_level: str, trend: str, metric_name: str
    ) -> str:
        if risk_level == "critical":
            return f"URGENT: {metric_name} is above threshold. Immediate scaling required."
        elif risk_level == "high":
            return f"WARNING: {metric_name} approaching threshold. Plan scaling within 24-48 hours."
        elif risk_level == "medium" and trend == "increasing":
            return f"ADVISORY: {metric_name} trending upward. Monitor closely and plan capacity."
        return f"OK: {metric_name} within normal range."

    def think(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        observations = context.get("accumulated_observations", [])
        step_count = len(observations)
        ci_id = context.get("ci_id")

        if step_count == 0 and ci_id:
            return {
                "action": "get_current_metrics",
                "action_input": {"ci_id": ci_id},
                "reasoning": "Getting current metric values for the CI",
            }
        elif step_count == 1 and ci_id:
            # Analyze the most critical metric (usually CPU or memory)
            return {
                "action": "analyze_saturation_risk",
                "action_input": {"ci_id": ci_id, "metric_name": "cpu_utilization", "threshold": 80},
                "reasoning": "Analyzing CPU saturation risk",
            }
        elif step_count == 2 and ci_id:
            return {
                "action": "get_dependent_services",
                "action_input": {"ci_id": ci_id},
                "reasoning": "Identifying services that would be affected by capacity issues",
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
        return len(context.get("accumulated_observations", [])) >= 3

    def format_final_answer(self, context: dict[str, Any]) -> str:
        observations = context.get("accumulated_observations", [])

        report = ["## Capacity Analysis Report\n"]

        for obs in observations:
            action = obs.get("action", "")
            data = obs.get("observation", {})

            if action == "get_current_metrics":
                report.append("### Current Metrics")
                for m in data.get("metrics", []):
                    report.append(f"- {m['name']}: {m['value']} {m.get('unit', '')}")

            elif action == "analyze_saturation_risk":
                report.append("\n### Saturation Risk Analysis")
                report.append(f"- Metric: {data.get('metric_name')}")
                report.append(f"- Current: {data.get('current_value'):.1f}")
                report.append(f"- Threshold: {data.get('threshold')}")
                report.append(f"- Risk Level: **{data.get('risk_level', 'unknown').upper()}**")
                report.append(f"- Trend: {data.get('trend')}")
                report.append(f"\n**Recommendation:** {data.get('recommendation')}")

            elif action == "get_dependent_services":
                report.append("\n### Impact Analysis")
                services = data.get("services", [])
                report.append(f"- Total dependents: {data.get('total_dependents', 0)}")
                if services:
                    report.append(f"- Affected services: {', '.join(services)}")

        return "\n".join(report)
