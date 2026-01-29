"""Base agent class and common types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class AgentState(str, Enum):
    """Agent execution states."""

    IDLE = "idle"
    THINKING = "thinking"
    EXECUTING = "executing"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentStep:
    """A single step in agent execution."""

    step_number: int
    action: str
    input_data: dict[str, Any]
    output_data: Optional[dict[str, Any]] = None
    reasoning: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_ms: Optional[int] = None


@dataclass
class AgentResult:
    """Result from agent execution."""

    agent_name: str
    task_id: str
    state: AgentState
    final_answer: Optional[str] = None
    steps: list[AgentStep] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    @property
    def duration_ms(self) -> Optional[int]:
        if self.completed_at and self.started_at:
            return int((self.completed_at - self.started_at).total_seconds() * 1000)
        return None


class BaseAgent(ABC):
    """
    Base class for all agents in the system.
    Implements a multi-step reasoning loop with tool usage.
    """

    def __init__(self, name: str, max_iterations: int = 10):
        self.name = name
        self.max_iterations = max_iterations
        self.state = AgentState.IDLE
        self._current_task_id: Optional[str] = None

    @abstractmethod
    def get_available_tools(self) -> list[dict[str, Any]]:
        """Return list of tools available to this agent."""
        pass

    @abstractmethod
    def think(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        """
        Determine the next action to take.
        Returns: {"action": str, "action_input": dict, "reasoning": str}
        """
        pass

    @abstractmethod
    def execute_action(self, action: str, action_input: dict[str, Any]) -> dict[str, Any]:
        """Execute a specific action and return results."""
        pass

    @abstractmethod
    def should_finish(self, context: dict[str, Any]) -> bool:
        """Determine if the agent should finish execution."""
        pass

    @abstractmethod
    def format_final_answer(self, context: dict[str, Any]) -> str:
        """Format the final answer from accumulated context."""
        pass

    def run(self, task: str, initial_context: Optional[dict[str, Any]] = None) -> AgentResult:
        """
        Run the agent on a task.
        Implements the core agent loop: think -> act -> observe.
        """
        self._current_task_id = str(uuid.uuid4())
        self.state = AgentState.THINKING

        result = AgentResult(
            agent_name=self.name,
            task_id=self._current_task_id,
            state=AgentState.EXECUTING,
        )

        context = initial_context or {}
        context["task"] = task
        context["accumulated_observations"] = []

        try:
            for iteration in range(self.max_iterations):
                # Think: Decide what to do next
                self.state = AgentState.THINKING
                thought = self.think(task, context)

                step = AgentStep(
                    step_number=iteration + 1,
                    action=thought.get("action", "unknown"),
                    input_data=thought.get("action_input", {}),
                    reasoning=thought.get("reasoning"),
                )

                # Check if we should finish
                if thought.get("action") == "finish" or self.should_finish(context):
                    self.state = AgentState.COMPLETED
                    result.final_answer = self.format_final_answer(context)
                    result.state = AgentState.COMPLETED
                    result.completed_at = datetime.utcnow()
                    result.steps.append(step)
                    break

                # Act: Execute the chosen action
                self.state = AgentState.EXECUTING
                start_time = datetime.utcnow()

                try:
                    observation = self.execute_action(
                        thought.get("action", ""),
                        thought.get("action_input", {}),
                    )
                    step.output_data = observation
                    context["accumulated_observations"].append({
                        "action": thought.get("action"),
                        "observation": observation,
                    })
                except Exception as e:
                    step.output_data = {"error": str(e)}
                    context["accumulated_observations"].append({
                        "action": thought.get("action"),
                        "observation": {"error": str(e)},
                    })

                step.duration_ms = int(
                    (datetime.utcnow() - start_time).total_seconds() * 1000
                )
                result.steps.append(step)

            else:
                # Max iterations reached
                result.state = AgentState.COMPLETED
                result.final_answer = self.format_final_answer(context)
                result.metadata["max_iterations_reached"] = True
                result.completed_at = datetime.utcnow()

        except Exception as e:
            self.state = AgentState.FAILED
            result.state = AgentState.FAILED
            result.error = str(e)
            result.completed_at = datetime.utcnow()

        return result


class ToolDefinition:
    """Definition of a tool available to agents."""

    def __init__(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        handler: callable,
    ):
        self.name = name
        self.description = description
        self.parameters = parameters
        self.handler = handler

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for LLM tool format."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }

    def execute(self, **kwargs) -> Any:
        """Execute the tool with given parameters."""
        return self.handler(**kwargs)
