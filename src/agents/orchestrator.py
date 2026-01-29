"""Agent orchestrator for coordinating multi-agent workflows."""

from typing import Any, Optional
from enum import Enum

from .base import AgentResult, AgentState
from .incident_agent import IncidentAgent
from .risk_agent import RiskAgent
from .capacity_agent import CapacityAgent
from .anomaly_agent import AnomalyAgent


class AgentType(str, Enum):
    """Available agent types."""

    INCIDENT = "incident"
    RISK = "risk"
    CAPACITY = "capacity"
    ANOMALY = "anomaly"


class AgentOrchestrator:
    """
    Orchestrates multiple agents to handle complex workflows.

    The orchestrator:
    - Routes requests to appropriate agents
    - Coordinates multi-agent workflows
    - Aggregates results from multiple agents
    - Handles agent failures gracefully
    """

    def __init__(self):
        self._agents = {
            AgentType.INCIDENT: IncidentAgent(),
            AgentType.RISK: RiskAgent(),
            AgentType.CAPACITY: CapacityAgent(),
            AgentType.ANOMALY: AnomalyAgent(),
        }

    def get_agent(self, agent_type: AgentType):
        """Get a specific agent."""
        return self._agents.get(agent_type)

    def route_query(self, query: str) -> AgentType:
        """
        Route a natural language query to the appropriate agent.
        Uses keyword matching for simplicity; could use LLM for better routing.
        """
        query_lower = query.lower()

        # Incident-related keywords
        if any(word in query_lower for word in [
            "incident", "outage", "failure", "down", "error",
            "root cause", "investigate", "broken", "not working"
        ]):
            return AgentType.INCIDENT

        # Risk/Change-related keywords
        if any(word in query_lower for word in [
            "change", "deploy", "upgrade", "update", "risk",
            "approval", "schedule", "maintenance", "release"
        ]):
            return AgentType.RISK

        # Capacity-related keywords
        if any(word in query_lower for word in [
            "capacity", "memory", "cpu", "disk", "full",
            "saturation", "performance", "slow", "resource"
        ]):
            return AgentType.CAPACITY

        # Anomaly-related keywords
        if any(word in query_lower for word in [
            "anomaly", "drift", "orphan", "zombie", "unused",
            "abnormal", "suspicious", "audit"
        ]):
            return AgentType.ANOMALY

        # Default to incident agent for general queries
        return AgentType.INCIDENT

    def run_single_agent(
        self,
        agent_type: AgentType,
        task: str,
        context: Optional[dict[str, Any]] = None,
    ) -> AgentResult:
        """Run a single agent on a task."""
        agent = self._agents.get(agent_type)
        if not agent:
            raise ValueError(f"Unknown agent type: {agent_type}")

        return agent.run(task, context)

    def run_auto(
        self,
        query: str,
        context: Optional[dict[str, Any]] = None,
    ) -> AgentResult:
        """
        Automatically route query to appropriate agent and run.
        """
        agent_type = self.route_query(query)
        return self.run_single_agent(agent_type, query, context)

    def run_workflow(
        self,
        workflow_name: str,
        context: dict[str, Any],
    ) -> dict[str, AgentResult]:
        """
        Run a predefined multi-agent workflow.

        Workflows:
        - full_incident_analysis: Incident → Risk → Capacity
        - change_review: Risk → Anomaly
        - health_check: Capacity → Anomaly
        """
        results = {}

        if workflow_name == "full_incident_analysis":
            # First: Incident analysis
            incident_task = context.get("incident_description", "Unknown incident")
            results["incident"] = self.run_single_agent(
                AgentType.INCIDENT,
                incident_task,
                context,
            )

            # If we have affected CIs, also run risk assessment
            ci_ids = context.get("ci_ids", [])
            if ci_ids:
                results["risk"] = self.run_single_agent(
                    AgentType.RISK,
                    f"Assess risk for CIs affected by: {incident_task}",
                    {"ci_ids": ci_ids, "task": incident_task},
                )

                # Run capacity analysis
                results["capacity"] = self.run_single_agent(
                    AgentType.CAPACITY,
                    f"Analyze capacity for affected CIs",
                    {"ci_id": ci_ids[0]},
                )

        elif workflow_name == "change_review":
            change_task = context.get("change_description", "Unknown change")
            ci_ids = context.get("ci_ids", [])

            # Risk assessment
            results["risk"] = self.run_single_agent(
                AgentType.RISK,
                change_task,
                {"ci_ids": ci_ids, "task": change_task},
            )

            # Anomaly check
            results["anomaly"] = self.run_single_agent(
                AgentType.ANOMALY,
                "Check for anomalies in infrastructure related to change",
                context,
            )

        elif workflow_name == "health_check":
            # Capacity analysis
            ci_id = context.get("ci_id")
            if ci_id:
                results["capacity"] = self.run_single_agent(
                    AgentType.CAPACITY,
                    "Analyze capacity and resource utilization",
                    {"ci_id": ci_id},
                )

            # Anomaly detection
            results["anomaly"] = self.run_single_agent(
                AgentType.ANOMALY,
                "Detect anomalies and configuration drift",
                context,
            )

        return results

    def get_workflow_summary(self, results: dict[str, AgentResult]) -> str:
        """Generate a summary of workflow results."""
        summary_parts = ["# Workflow Execution Summary\n"]

        for agent_name, result in results.items():
            summary_parts.append(f"## {agent_name.title()} Agent")
            summary_parts.append(f"- Status: {result.state.value}")
            summary_parts.append(f"- Steps: {result.total_steps}")

            if result.duration_ms:
                summary_parts.append(f"- Duration: {result.duration_ms}ms")

            if result.error:
                summary_parts.append(f"- Error: {result.error}")
            elif result.final_answer:
                summary_parts.append(f"\n{result.final_answer}")

            summary_parts.append("")

        return "\n".join(summary_parts)
