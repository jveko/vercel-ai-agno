"""
Type definitions for Vercel AI SDK Stream Protocol v1.

This module implements types for the Vercel AI SDK UI Message Stream Protocol.
Supports both legacy v5 format and the newer v6 parts-based format.

Protocol Reference: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol

Version Compatibility:
- EventType, FinishReason: Protocol v1 core events
- ToolInvocation, VercelMessage: Legacy v5 format (for backwards compatibility)
- UIMessage, TextPart, ToolPart, etc.: v6 parts-based format (recommended)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class EventType(str, Enum):
    """
    Vercel AI SDK stream event types (Protocol v1).

    These are the core events emitted during streaming responses.
    """

    # Message lifecycle
    START = "start"
    FINISH = "finish"

    # Step boundaries
    START_STEP = "start-step"
    FINISH_STEP = "finish-step"

    # Text content
    TEXT_START = "text-start"
    TEXT_DELTA = "text-delta"
    TEXT_END = "text-end"

    # Reasoning/thinking content
    REASONING_START = "reasoning-start"
    REASONING_DELTA = "reasoning-delta"
    REASONING_END = "reasoning-end"

    # Tool invocations
    TOOL_INPUT_START = "tool-input-start"
    TOOL_INPUT_DELTA = "tool-input-delta"
    TOOL_INPUT_AVAILABLE = "tool-input-available"
    TOOL_OUTPUT_AVAILABLE = "tool-output-available"

    # Sources and files
    SOURCE_URL = "source-url"
    SOURCE_DOCUMENT = "source-document"
    FILE = "file"

    # Custom data and errors
    DATA = "data"
    ERROR = "error"


class FinishReason(str, Enum):
    """Reasons for stream completion."""

    STOP = "stop"
    TOOL_CALLS = "tool-calls"
    LENGTH = "length"
    CONTENT_FILTER = "content-filter"
    ERROR = "error"


class DelegationToolName(str, Enum):
    """
    Tool names used for team member delegation.

    These are recognized by the adapter to emit delegation events
    instead of standard tool events.
    """

    DELEGATE_TO_MEMBERS = "delegate_task_to_members"
    DELEGATE_TO_MEMBER = "delegate_task_to_member"


# Set for O(1) lookup
DELEGATION_TOOL_NAMES: frozenset[str] = frozenset(t.value for t in DelegationToolName)


@dataclass(frozen=True)
class StreamHeaders:
    """Default headers for Vercel AI SDK streams."""

    STREAM_HEADER: str = "x-vercel-ai-ui-message-stream"
    STREAM_HEADER_VALUE: str = "v1"


@dataclass
class ToolInvocation:
    """
    Vercel AI SDK tool invocation format (legacy v5).

    Deprecated: Prefer ToolPart for new implementations.
    """

    state: str  # "partial-call" | "call" | "result"
    toolCallId: str
    toolName: str
    args: dict | None = None
    result: Any | None = None

    def to_dict(self) -> dict:
        d = {
            "state": self.state,
            "toolCallId": self.toolCallId,
            "toolName": self.toolName,
        }
        if self.args is not None:
            d["args"] = self.args
        if self.result is not None:
            d["result"] = self.result
        return d


@dataclass
class VercelMessage:
    """
    Vercel AI SDK message format (legacy v5).

    Deprecated: Prefer UIMessage for new implementations.
    """

    role: str  # "user" | "assistant" | "system"
    content: str
    toolInvocations: list[ToolInvocation] | None = None

    def to_dict(self) -> dict:
        d = {"role": self.role, "content": self.content}
        if self.toolInvocations:
            d["toolInvocations"] = [t.to_dict() for t in self.toolInvocations]
        return d


# AI SDK v6 Part Types


class ToolState(str, Enum):
    """Tool invocation states in AI SDK v6."""

    INPUT_STREAMING = "input-streaming"
    INPUT_AVAILABLE = "input-available"
    APPROVAL_REQUESTED = "approval-requested"
    APPROVAL_RESPONDED = "approval-responded"
    OUTPUT_AVAILABLE = "output-available"
    OUTPUT_ERROR = "output-error"
    OUTPUT_DENIED = "output-denied"


class PartState(str, Enum):
    """Part streaming states."""

    STREAMING = "streaming"
    DONE = "done"


@dataclass
class TextPart:
    """Text content part."""

    text: str
    state: str = "done"

    def to_dict(self) -> dict:
        return {"type": "text", "text": self.text, "state": self.state}


@dataclass
class ReasoningPart:
    """Reasoning/thinking content part."""

    text: str
    state: str = "done"

    def to_dict(self) -> dict:
        return {"type": "reasoning", "text": self.text, "state": self.state}


@dataclass
class StepStartPart:
    """Step boundary marker."""

    def to_dict(self) -> dict:
        return {"type": "step-start"}


@dataclass
class ToolPart:
    """
    Tool invocation part (AI SDK v6 format).

    Represents a tool call with its current state, input arguments,
    and optional output or error.
    """

    toolName: str
    toolCallId: str
    state: str  # ToolState value
    input: dict | None = None
    output: Any | None = None
    errorText: str | None = None

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "type": f"tool-{self.toolName}",
            "toolCallId": self.toolCallId,
            "state": self.state,
        }
        if self.input is not None:
            d["input"] = self.input
        if self.output is not None:
            d["output"] = self.output
        if self.errorText is not None:
            d["errorText"] = self.errorText
        return d


@dataclass
class FilePart:
    """File content part."""

    url: str
    mediaType: str
    filename: str | None = None

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "type": "file",
            "url": self.url,
            "mediaType": self.mediaType,
        }
        if self.filename:
            d["filename"] = self.filename
        return d


@dataclass
class SourceUrlPart:
    """Source URL reference part."""

    id: str
    url: str
    title: str | None = None

    def to_dict(self) -> dict:
        d: dict[str, Any] = {"type": "source-url", "id": self.id, "url": self.url}
        if self.title:
            d["title"] = self.title
        return d


@dataclass
class UIMessage:
    """
    AI SDK v6 UIMessage format with parts-based content.

    This is the recommended format for new implementations.
    Messages contain an array of typed parts (text, reasoning, tool, etc.)
    instead of a single content string.
    """

    id: str
    role: str  # "user" | "assistant" | "system"
    parts: list[Any]  # List of part objects
    metadata: dict | None = None

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "id": self.id,
            "role": self.role,
            "parts": [p.to_dict() if hasattr(p, "to_dict") else p for p in self.parts],
        }
        if self.metadata:
            d["metadata"] = self.metadata
        return d


# Team Orchestration Types


class DataEventType(str, Enum):
    """
    Custom data event types for team orchestration.

    These events are prefixed with "data-" in the stream and provide
    visibility into multi-agent workflows.
    """

    # Agent lifecycle
    AGENT_START = "agent-start"
    AGENT_COMPLETE = "agent-complete"

    # Delegation tracking
    DELEGATION_START = "delegation-start"
    DELEGATION_COMPLETE = "delegation-complete"

    # Agent-attributed reasoning events
    AGENT_REASONING_START = "agent-reasoning-start"
    AGENT_REASONING_DELTA = "agent-reasoning-delta"
    AGENT_REASONING_END = "agent-reasoning-end"

    # Agent-attributed text events
    AGENT_TEXT_START = "agent-text-start"
    AGENT_TEXT_DELTA = "agent-text-delta"
    AGENT_TEXT_END = "agent-text-end"

    # Agent-attributed tool events
    AGENT_TOOL_INPUT_START = "agent-tool-input-start"
    AGENT_TOOL_INPUT_AVAILABLE = "agent-tool-input-available"
    AGENT_TOOL_OUTPUT_AVAILABLE = "agent-tool-output-available"


class AgentRole(str, Enum):
    """Role of an agent in a team context."""

    LEADER = "leader"
    MEMBER = "member"


@dataclass
class AgentContext:
    """
    Agent identity for attribution events.

    Provides context about which agent is producing content
    in a multi-agent (team) scenario.
    """

    agent_id: str
    agent_name: str
    role: str  # AgentRole value
    run_id: str | None = None
    parent_run_id: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    model: str | None = None
    model_provider: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "agentId": self.agent_id,
            "agentName": self.agent_name,
            "role": self.role,
            "runId": self.run_id,
            "parentRunId": self.parent_run_id,
            "teamId": self.team_id,
            "teamName": self.team_name,
        }
        if self.model:
            result["model"] = self.model
        if self.model_provider:
            result["modelProvider"] = self.model_provider
        return result


@dataclass
class DelegationInfo:
    """
    Delegation event payload.

    Describes which agent is delegating to which other agents,
    and optionally what task is being delegated.
    """

    from_agent_id: str
    from_agent_name: str
    to_agents: list[dict[str, str]]  # [{agentId, agentName}]
    task_description: str | None = None
    run_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "fromAgentId": self.from_agent_id,
            "fromAgentName": self.from_agent_name,
            "toAgents": self.to_agents,
            "taskDescription": self.task_description,
            "runId": self.run_id,
        }
