"""Stream state management for Vercel AI SDK adapter."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import uuid4

if TYPE_CHECKING:
    from .types import DelegationInfo

# Maximum number of completed tool calls to track (prevents memory leak)
MAX_COMPLETED_TOOL_CALLS = 1000


def _generate_id(prefix: str) -> str:
    """Generate a unique ID with the given prefix."""
    return f"{prefix}_{uuid4().hex[:24]}"


@dataclass(slots=True)
class AgentStackEntry:
    """
    Tracks an active agent in the execution stack.

    Used to maintain context about which agent is currently producing
    content in multi-agent (team) scenarios.
    """

    agent_id: str
    agent_name: str
    role: str  # "leader" | "member"
    run_id: str | None = None
    parent_run_id: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    model: str | None = None
    model_provider: str | None = None


@dataclass
class StreamState:
    """
    Tracks state during stream processing.

    Maintains information about the current message, active content blocks,
    tool calls, and agent context for proper event sequencing.

    Note: Uses bounded collections for tool call tracking to prevent
    memory leaks during long-running streams.
    """

    message_id: str = field(default_factory=lambda: _generate_id("msg"))
    current_text_id: str | None = None
    current_reasoning_id: str | None = None
    active_tool_calls: set[str] = field(default_factory=set)
    # Use deque with maxlen for bounded memory usage
    _completed_tool_calls: deque[str] = field(
        default_factory=lambda: deque(maxlen=MAX_COMPLETED_TOOL_CALLS)
    )
    current_step: int = 0
    step_started: bool = False
    message_started: bool = False
    message_finished: bool = False
    pending_metrics: dict | None = None

    # Team orchestration tracking
    agent_stack: list[AgentStackEntry] = field(default_factory=list)
    current_agent: AgentStackEntry | None = None
    pending_delegation: DelegationInfo | None = None
    delegation_tool_call_ids: set[str] = field(default_factory=set)

    @property
    def completed_tool_calls(self) -> set[str]:
        """
        Get the set of completed tool call IDs.

        Note: Returns a set view for O(1) lookup. The underlying storage
        is bounded to prevent memory leaks.
        """
        return set(self._completed_tool_calls)

    def mark_tool_completed(self, tool_call_id: str) -> None:
        """
        Mark a tool call as completed.

        Uses a bounded deque internally to prevent memory leaks during
        streams with many tool calls.
        """
        self._completed_tool_calls.append(tool_call_id)

    def is_tool_completed(self, tool_call_id: str) -> bool:
        """Check if a tool call has been completed."""
        return tool_call_id in self._completed_tool_calls

    def new_text_id(self) -> str:
        """Generate and set a new text block ID."""
        self.current_text_id = _generate_id("text")
        return self.current_text_id

    def new_reasoning_id(self) -> str:
        """Generate and set a new reasoning block ID."""
        self.current_reasoning_id = _generate_id("reasoning")
        return self.current_reasoning_id

    def reset(self) -> None:
        """Reset state for a new stream."""
        self.message_id = _generate_id("msg")
        self.current_text_id = None
        self.current_reasoning_id = None
        self.active_tool_calls.clear()
        self._completed_tool_calls.clear()
        self.current_step = 0
        self.step_started = False
        self.message_started = False
        self.message_finished = False
        self.pending_metrics = None
        # Reset team tracking
        self.agent_stack.clear()
        self.current_agent = None
        self.pending_delegation = None
        self.delegation_tool_call_ids.clear()

    def close_text(self) -> str | None:
        """Close the current text block and return its ID if it was open."""
        text_id = self.current_text_id
        self.current_text_id = None
        return text_id

    def close_reasoning(self) -> str | None:
        """Close the current reasoning block and return its ID if it was open."""
        reasoning_id = self.current_reasoning_id
        self.current_reasoning_id = None
        return reasoning_id

    def push_agent(self, entry: AgentStackEntry) -> None:
        """Push agent onto stack when they start working."""
        self.agent_stack.append(entry)
        self.current_agent = entry

    def pop_agent(self) -> AgentStackEntry | None:
        """Pop agent from stack when they complete."""
        if self.agent_stack:
            popped = self.agent_stack.pop()
            self.current_agent = self.agent_stack[-1] if self.agent_stack else None
            return popped
        return None
