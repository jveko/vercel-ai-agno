"""
Utility functions for Vercel AI SDK adapter.

Handles message conversion and stream event mapping.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any
from uuid import uuid4

from .encoder import SSEEncoder
from .events import EventBuilder, convert_agno_metrics_to_ai_sdk_usage
from .state import AgentStackEntry, StreamState
from .types import (
    DELEGATION_TOOL_NAMES,
    AgentContext,
    DelegationInfo,
    FinishReason,
    ToolState,
)

logger = logging.getLogger(__name__)


class StreamProcessingError(Exception):
    """Error during stream processing that should be reported to the client."""

    pass


# Re-export for backwards compatibility
__all__ = [
    "DELEGATION_TOOL_NAMES",
    "convert_agno_runs_to_vercel_messages",
    "convert_agno_runs_to_vercel_messages_v6",
    "convert_messages",
    "map_agno_stream",
    "StreamProcessingError",
]


def convert_agno_runs_to_vercel_messages_v6(
    runs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Convert Agno runs API response to Vercel AI SDK v6 UIMessage format.

    AI SDK v6 uses a parts-based architecture:
    - messages[].parts[]: array of typed parts
    - Parts include: text, reasoning, tool-{name}, step-start, file, source-url
    - Tool parts use: state (input-available/output-available), input, output

    Args:
        runs: List of run objects from Agno API, each containing messages and tools.

    Returns:
        List of UIMessage dicts with id, role, and parts array.
        Empty list if runs is empty or contains no messages.

    Example:
        >>> runs = [{"messages": [{"role": "user", "content": "Hello"}], "tools": []}]
        >>> result = convert_agno_runs_to_vercel_messages_v6(runs)
        >>> result[0]["parts"][0]["text"]
        'Hello'
    """
    vercel_messages: list[dict[str, Any]] = []

    for run in runs:
        messages = run.get("messages", [])
        tools_map = {
            t["tool_call_id"]: t for t in run.get("tools", []) if t.get("tool_call_id")
        }

        pending_tool_parts: dict[str, dict] = {}

        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", "") or ""
            msg_id = msg.get("id") or f"msg_{uuid4().hex[:24]}"
            reasoning_content = msg.get("reasoning_content")

            if role in ["system", "user"]:
                parts = []
                if content:
                    parts.append({"type": "text", "text": content, "state": "done"})
                vercel_messages.append(
                    {
                        "id": msg_id,
                        "role": role,
                        "parts": parts,
                    }
                )

            elif role == "assistant":
                parts: list[dict[str, Any]] = []

                parts.append({"type": "step-start"})

                if reasoning_content:
                    parts.append(
                        {
                            "type": "reasoning",
                            "text": reasoning_content,
                            "state": "done",
                        }
                    )

                tool_calls = msg.get("tool_calls", [])
                if tool_calls:
                    for tc in tool_calls:
                        tc_id = tc.get("id")
                        func = tc.get("function", {})
                        tool_name = func.get("name", "unknown")
                        args_str = func.get("arguments", "{}")

                        try:
                            input_args = (
                                json.loads(args_str)
                                if isinstance(args_str, str)
                                else args_str
                            )
                        except json.JSONDecodeError:
                            input_args = {"raw": args_str}

                        tool_part: dict[str, Any] = {
                            "type": f"tool-{tool_name}",
                            "toolCallId": tc_id,
                            "state": ToolState.INPUT_AVAILABLE.value,
                            "input": input_args,
                        }

                        if tc_id in tools_map:
                            tool_part["state"] = ToolState.OUTPUT_AVAILABLE.value
                            tool_part["output"] = tools_map[tc_id].get("result")

                        parts.append(tool_part)
                        pending_tool_parts[tc_id] = tool_part

                if content:
                    parts.append(
                        {
                            "type": "text",
                            "text": content,
                            "state": "done",
                        }
                    )

                vercel_messages.append(
                    {
                        "id": msg_id,
                        "role": "assistant",
                        "parts": parts,
                    }
                )

            elif role == "tool":
                tool_call_id = msg.get("tool_call_id")
                if tool_call_id and tool_call_id in pending_tool_parts:
                    pending_tool_parts[tool_call_id]["state"] = (
                        ToolState.OUTPUT_AVAILABLE.value
                    )
                    pending_tool_parts[tool_call_id]["output"] = content

    return vercel_messages


def convert_agno_runs_to_vercel_messages(
    runs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Convert Agno runs API response to Vercel AI SDK message format.

    Uses v6 parts-based format by default.

    Args:
        runs: List of run objects from Agno API.

    Returns:
        List of UIMessage dicts in v6 format.
    """
    return convert_agno_runs_to_vercel_messages_v6(runs)


def convert_messages(messages: list[dict[str, Any]]) -> list[Any]:
    """
    Convert Vercel AI SDK messages to Agno Message objects.

    Handles:
    - Standard text messages
    - AI SDK v6 parts format
    - Multi-part content (text + images)
    - Tool invocation results

    Args:
        messages: List of messages from Vercel AI SDK frontend.

    Returns:
        List of Agno Message objects ready for agent/team consumption.
    """
    from agno.models.message import Message as AgnoMessage

    result: list[AgnoMessage] = []

    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content")
        parts = msg.get("parts")

        text_content = _extract_text_content(content, parts)
        if text_content:
            result.append(AgnoMessage(role=role, content=text_content))

        for tool_msg in _extract_tool_results(msg):
            result.append(tool_msg)

    return result


def _extract_text_content(
    content: Any, parts: list[dict[str, Any]] | None
) -> str | None:
    """Extract text content from message content or parts."""
    if parts and isinstance(parts, list):
        texts = [p.get("text", "") for p in parts if p.get("type") == "text"]
        return " ".join(texts) if texts else None

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        texts = [p.get("text", "") for p in content if p.get("type") == "text"]
        return " ".join(texts) if texts else None

    return None


def _extract_tool_results(msg: dict[str, Any]) -> list[Any]:
    """Extract tool invocation results as messages."""
    from agno.models.message import Message as AgnoMessage

    result = []
    for tool_inv in msg.get("toolInvocations", []):
        if tool_inv.get("state") == "result":
            tool_name = tool_inv.get("toolName", "unknown")
            tool_result = tool_inv.get("result", {})
            result_str = (
                json.dumps(tool_result)
                if isinstance(tool_result, dict)
                else str(tool_result)
            )
            result.append(
                AgnoMessage(
                    role="user",
                    content=f"Tool '{tool_name}' returned: {result_str}",
                )
            )
    return result


# ============================================================================
# Stream Event Handlers
# ============================================================================


async def _close_agent_content_blocks(
    state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Close any open content blocks for the current agent."""
    agent_id, agent_name, role = _get_current_agent_info(state)

    if reasoning_id := state.close_reasoning():
        yield encoder.encode(EventBuilder.reasoning_end(reasoning_id))
        yield encoder.encode(
            EventBuilder.agent_reasoning_end(agent_id, agent_name, role, reasoning_id)
        )

    if text_id := state.close_text():
        yield encoder.encode(EventBuilder.text_end(text_id))
        yield encoder.encode(
            EventBuilder.agent_text_end(agent_id, agent_name, role, text_id)
        )


def _get_current_agent_info(state: StreamState) -> tuple[str, str, str]:
    """Get (agent_id, agent_name, role) from current agent in state."""
    agent = state.current_agent
    if agent:
        return agent.agent_id, agent.agent_name, agent.role
    return "", "", "leader"


async def _handle_run_start(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Handle agent/team run start events."""
    ctx = _get_agent_context_from_event(event)
    if not ctx:
        return

    # Check if this is a new agent (different from current)
    if state.current_agent:
        if (
            state.current_agent.agent_id == ctx.agent_id
            and state.current_agent.run_id == ctx.run_id
        ):
            return  # Same agent, skip

        # Close content blocks from previous agent
        async for chunk in _close_agent_content_blocks(state, encoder):
            yield chunk

    entry = AgentStackEntry(
        agent_id=ctx.agent_id,
        agent_name=ctx.agent_name,
        role=ctx.role,
        run_id=ctx.run_id,
        parent_run_id=ctx.parent_run_id,
        team_id=ctx.team_id,
        team_name=ctx.team_name,
        model=ctx.model,
        model_provider=ctx.model_provider,
    )
    state.push_agent(entry)

    yield encoder.encode(EventBuilder.agent_start(ctx))

    # Handle step transition
    if state.current_step > 0 and state.step_started:
        yield encoder.encode(EventBuilder.finish_step())
        yield encoder.encode(EventBuilder.start_step())
    state.current_step += 1


async def _handle_reasoning(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Emit reasoning content events with agent attribution."""
    reasoning = getattr(event, "reasoning_content", None)
    if not reasoning:
        return

    agent_id, agent_name, role = _get_current_agent_info(state)

    # Close text block if open (reasoning comes before text)
    if text_id := state.close_text():
        yield encoder.encode(EventBuilder.text_end(text_id))
        yield encoder.encode(
            EventBuilder.agent_text_end(agent_id, agent_name, role, text_id)
        )

    reasoning_id = state.current_reasoning_id
    if reasoning_id is None:
        reasoning_id = state.new_reasoning_id()
        yield encoder.encode(EventBuilder.reasoning_start(reasoning_id))
        yield encoder.encode(
            EventBuilder.agent_reasoning_start(agent_id, agent_name, role, reasoning_id)
        )

    yield encoder.encode(EventBuilder.reasoning_delta(reasoning_id, str(reasoning)))
    yield encoder.encode(
        EventBuilder.agent_reasoning_delta(
            agent_id, agent_name, role, reasoning_id, str(reasoning)
        )
    )


async def _handle_content(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Emit text and reasoning content events with agent attribution."""
    content = getattr(event, "content", None)
    reasoning = getattr(event, "reasoning_content", None)

    if reasoning == "":
        reasoning = None

    agent_id, agent_name, role = _get_current_agent_info(state)

    # Handle reasoning content
    if reasoning:
        if text_id := state.close_text():
            yield encoder.encode(EventBuilder.text_end(text_id))
            yield encoder.encode(
                EventBuilder.agent_text_end(agent_id, agent_name, role, text_id)
            )

        reasoning_id = state.current_reasoning_id
        if reasoning_id is None:
            reasoning_id = state.new_reasoning_id()
            yield encoder.encode(EventBuilder.reasoning_start(reasoning_id))
            yield encoder.encode(
                EventBuilder.agent_reasoning_start(
                    agent_id, agent_name, role, reasoning_id
                )
            )

        yield encoder.encode(EventBuilder.reasoning_delta(reasoning_id, str(reasoning)))
        yield encoder.encode(
            EventBuilder.agent_reasoning_delta(
                agent_id, agent_name, role, reasoning_id, str(reasoning)
            )
        )

    # Handle text content
    if content:
        if reasoning_id := state.close_reasoning():
            yield encoder.encode(EventBuilder.reasoning_end(reasoning_id))
            yield encoder.encode(
                EventBuilder.agent_reasoning_end(
                    agent_id, agent_name, role, reasoning_id
                )
            )

        text_id = state.current_text_id
        if text_id is None:
            text_id = state.new_text_id()
            yield encoder.encode(EventBuilder.text_start(text_id))
            yield encoder.encode(
                EventBuilder.agent_text_start(agent_id, agent_name, role, text_id)
            )

        yield encoder.encode(EventBuilder.text_delta(text_id, str(content)))
        yield encoder.encode(
            EventBuilder.agent_text_delta(
                agent_id, agent_name, role, text_id, str(content)
            )
        )


async def _handle_tool_start(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Emit tool call start events with agent attribution."""
    tool = getattr(event, "tool", None)
    if not tool:
        return

    tool_call_id = getattr(tool, "tool_call_id", None) or f"call_{uuid4().hex[:24]}"
    tool_name = getattr(tool, "tool_name", "") or ""

    # Check if this is a delegation tool
    if tool_name in DELEGATION_TOOL_NAMES:
        async for chunk in _handle_delegation_start(event, state, encoder):
            yield chunk
        return

    if tool_call_id in state.active_tool_calls:
        return

    state.active_tool_calls.add(tool_call_id)

    tool_args = getattr(tool, "tool_args", {})
    agent_id, agent_name, role = _get_current_agent_info(state)

    if text_id := state.close_text():
        yield encoder.encode(EventBuilder.text_end(text_id))
        yield encoder.encode(
            EventBuilder.agent_text_end(agent_id, agent_name, role, text_id)
        )

    yield encoder.encode(EventBuilder.tool_input_start(tool_call_id, tool_name))
    yield encoder.encode(
        EventBuilder.agent_tool_input_start(
            agent_id, agent_name, role, tool_call_id, tool_name
        )
    )

    args = tool_args if isinstance(tool_args, dict) else {}
    yield encoder.encode(
        EventBuilder.tool_input_available(tool_call_id, tool_name, args)
    )
    yield encoder.encode(
        EventBuilder.agent_tool_input_available(
            agent_id, agent_name, role, tool_call_id, tool_name, args
        )
    )


async def _handle_tool_complete(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Emit tool call completion events with agent attribution."""
    tool = getattr(event, "tool", None)
    if not tool:
        return

    tool_call_id = getattr(tool, "tool_call_id", None) or f"call_{uuid4().hex[:24]}"
    tool_result = getattr(tool, "result", None)

    if state.is_tool_completed(tool_call_id):
        return

    # Skip standard tool events for delegation tools
    if tool_call_id in state.delegation_tool_call_ids:
        state.mark_tool_completed(tool_call_id)
        return

    state.mark_tool_completed(tool_call_id)

    agent_id, agent_name, role = _get_current_agent_info(state)

    if tool_result is not None:
        yield encoder.encode(
            EventBuilder.tool_output_available(tool_call_id, tool_result)
        )
        yield encoder.encode(
            EventBuilder.agent_tool_output_available(
                agent_id, agent_name, role, tool_call_id, tool_result
            )
        )


async def _handle_delegation_start(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Emit delegation-start from tool call args."""
    tool = getattr(event, "tool", None)
    if not tool:
        return

    tool_call_id = getattr(tool, "tool_call_id", None)
    tool_name = getattr(tool, "tool_name", "") or ""
    tool_args = getattr(tool, "tool_args", {}) or {}

    # Track this as a delegation tool call
    if tool_call_id:
        state.delegation_tool_call_ids.add(tool_call_id)

    current = state.current_agent
    info = DelegationInfo(
        from_agent_id=current.agent_id if current else "",
        from_agent_name=current.agent_name if current else "",
        to_agents=_extract_delegation_targets(tool_args, tool_name),
        task_description=tool_args.get("task") or tool_args.get("instructions"),
        run_id=current.run_id if current else None,
    )
    state.pending_delegation = info
    yield encoder.encode(EventBuilder.delegation_start(info))


async def _handle_agent_complete(
    state: StreamState, encoder: SSEEncoder, metrics: dict | None = None
) -> AsyncGenerator[bytes, None]:
    """Emit agent-complete event and pop from state."""
    # Close content blocks before popping
    async for chunk in _close_agent_content_blocks(state, encoder):
        yield chunk

    entry = state.pop_agent()
    if entry:
        ctx = AgentContext(
            agent_id=entry.agent_id,
            agent_name=entry.agent_name,
            role=entry.role,
            run_id=entry.run_id,
            parent_run_id=entry.parent_run_id,
            team_id=entry.team_id,
            team_name=entry.team_name,
        )
        usage = convert_agno_metrics_to_ai_sdk_usage(metrics) if metrics else None
        yield encoder.encode(EventBuilder.agent_complete(ctx, usage))


async def _handle_delegation_complete(
    state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Emit delegation-complete event."""
    if state.pending_delegation:
        yield encoder.encode(EventBuilder.delegation_complete(state.pending_delegation))
        state.pending_delegation = None


async def _finalize_stream(
    state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    """Finalize the stream by closing open blocks."""
    async for chunk in _close_agent_content_blocks(state, encoder):
        yield chunk

    if state.step_started:
        yield encoder.encode(EventBuilder.finish_step())
        state.step_started = False

    message_metadata = None
    if state.pending_metrics:
        message_metadata = {
            "usage": EventBuilder.usage_as_metadata(state.pending_metrics)
        }
        state.pending_metrics = None

    yield encoder.encode(EventBuilder.finish(message_metadata=message_metadata))
    state.message_finished = True


# ============================================================================
# Event Type Checking Helpers
# ============================================================================


def _is_run_start(event: Any, event_type: Any, team_events: Any) -> bool:
    from agno.agent import RunStartedEvent

    return event_type == team_events.run_started or isinstance(event, RunStartedEvent)


def _is_content(event: Any, event_type: Any, team_events: Any) -> bool:
    from agno.agent import RunContentEvent

    return event_type == team_events.run_content or isinstance(event, RunContentEvent)


def _is_tool_start(event: Any, event_type: Any, team_events: Any) -> bool:
    from agno.agent import ToolCallStartedEvent

    return event_type == team_events.tool_call_started or isinstance(
        event, ToolCallStartedEvent
    )


def _is_tool_complete(event: Any, event_type: Any, team_events: Any) -> bool:
    from agno.agent import ToolCallCompletedEvent

    return event_type == team_events.tool_call_completed or isinstance(
        event, ToolCallCompletedEvent
    )


def _is_error(event: Any, event_type: Any, team_events: Any) -> bool:
    from agno.agent import RunErrorEvent

    return event_type == team_events.run_error or isinstance(event, RunErrorEvent)


def _is_complete(event: Any, event_type: Any, team_events: Any) -> bool:
    from agno.agent import RunCompletedEvent

    return event_type == team_events.run_completed or isinstance(
        event, RunCompletedEvent
    )


def _get_error_message(event: Any) -> str:
    """Extract error message from event."""
    return str(
        getattr(event, "error", None)
        or getattr(event, "content", None)
        or "An unexpected error occurred"
    )


def _extract_metrics(event: Any) -> dict | None:
    """Extract metrics from a completed event."""
    metrics = getattr(event, "metrics", None)
    if metrics is None:
        return None

    if hasattr(metrics, "to_dict"):
        return metrics.to_dict()

    result = {}
    for field in [
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "cost",
        "reasoning_tokens",
        "time_to_first_token",
        "duration",
        "cache_read_tokens",
        "cache_write_tokens",
        "audio_input_tokens",
        "audio_output_tokens",
    ]:
        value = getattr(metrics, field, None)
        if value is not None and value != 0:
            result[field] = value

    return result if result else None


def _get_agent_context_from_event(event: Any) -> AgentContext | None:
    """Extract agent context from an Agno event."""
    agent_id = getattr(event, "agent_id", None)
    agent_name = getattr(event, "agent_name", None)
    team_id = getattr(event, "team_id", None)
    team_name = getattr(event, "team_name", None)
    run_id = getattr(event, "run_id", None)
    parent_run_id = getattr(event, "parent_run_id", None)

    if not agent_id and not team_id and not agent_name and not team_name:
        return None

    role = "member" if parent_run_id else "leader"
    model = getattr(event, "model", None) or None
    model_provider = getattr(event, "model_provider", None) or None

    return AgentContext(
        agent_id=agent_id or team_id or "",
        agent_name=agent_name or team_name or "Unknown",
        role=role,
        run_id=run_id,
        parent_run_id=parent_run_id,
        team_id=team_id,
        team_name=team_name,
        model=model,
        model_provider=model_provider,
    )


def _extract_delegation_targets(
    tool_args: dict, tool_name: str = ""
) -> list[dict[str, str]]:
    """Extract delegation target agents from tool arguments."""
    targets = []

    # Handle delegate_task_to_member (singular)
    member_id = tool_args.get("member_id")
    if member_id and isinstance(member_id, str):
        targets.append({"agentId": member_id, "agentName": member_id})

    # Handle explicit members list
    members = tool_args.get("members", [])
    if isinstance(members, list):
        for m in members:
            if isinstance(m, str):
                targets.append({"agentId": m, "agentName": m})
            elif isinstance(m, dict):
                targets.append(
                    {
                        "agentId": m.get(
                            "member_id", m.get("agent_id", m.get("id", ""))
                        ),
                        "agentName": m.get("agent_name", m.get("name", "")),
                    }
                )

    return targets


# ============================================================================
# Main Stream Mapper
# ============================================================================


async def map_agno_stream(
    agno_stream: AsyncIterator[Any],
    state: StreamState,
    encoder: SSEEncoder,
) -> AsyncIterator[bytes]:
    """
    Map Agno agent/team stream to Vercel AI SDK events.

    This is the core streaming logic that transforms Agno events
    into Vercel AI SDK protocol events.

    Args:
        agno_stream: Async iterator of Agno events from agent/team run.
        state: StreamState instance for tracking stream progress.
        encoder: SSEEncoder instance for encoding events.

    Yields:
        SSE-formatted bytes compatible with Vercel AI SDK.

    Raises:
        StreamProcessingError: For recoverable errors that should be
            reported to the client.
    """
    from agno.run.team import TeamRunEvent

    try:
        from agno.agent import ReasoningContentDeltaEvent  # type: ignore[attr-defined]
    except ImportError:
        ReasoningContentDeltaEvent = None  # type: ignore[assignment, misc]

    state.reset()

    try:
        # Start the message
        yield encoder.encode(EventBuilder.start(state.message_id))
        yield encoder.encode(EventBuilder.start_step())
        state.step_started = True
        state.message_started = True

        async for event in agno_stream:
            event_type = getattr(event, "event", None)

            # Route events to appropriate handlers
            if _is_run_start(event, event_type, TeamRunEvent):
                async for chunk in _handle_run_start(event, state, encoder):
                    yield chunk

            if ReasoningContentDeltaEvent and isinstance(
                event, ReasoningContentDeltaEvent
            ):
                async for chunk in _handle_reasoning(event, state, encoder):
                    yield chunk

            if _is_content(event, event_type, TeamRunEvent):
                async for chunk in _handle_content(event, state, encoder):
                    yield chunk

            if _is_tool_start(event, event_type, TeamRunEvent):
                async for chunk in _handle_tool_start(event, state, encoder):
                    yield chunk

            if _is_tool_complete(event, event_type, TeamRunEvent):
                async for chunk in _handle_tool_complete(event, state, encoder):
                    yield chunk

            if _is_error(event, event_type, TeamRunEvent):
                yield encoder.encode(EventBuilder.error(_get_error_message(event)))

            if _is_complete(event, event_type, TeamRunEvent):
                metrics = _extract_metrics(event)
                state.pending_metrics = metrics

                async for chunk in _handle_agent_complete(state, encoder, metrics):
                    yield chunk

                if state.pending_delegation and not state.agent_stack:
                    async for chunk in _handle_delegation_complete(state, encoder):
                        yield chunk

                if not state.agent_stack:
                    async for chunk in _finalize_stream(state, encoder):
                        yield chunk

        # Ensure stream is properly finalized
        if not state.message_finished:
            async for chunk in _finalize_stream(state, encoder):
                yield chunk

        yield encoder.done()

    except asyncio.CancelledError:
        # Client disconnected - cleanup and re-raise
        logger.debug("Stream cancelled by client")
        aclose = getattr(agno_stream, "aclose", None)
        if aclose is not None:
            await aclose()
        raise

    except StreamProcessingError as e:
        # Expected errors - send to client
        logger.warning("Stream processing error: %s", e)
        if state.current_text_id:
            yield encoder.encode(EventBuilder.text_end(state.current_text_id))
        yield encoder.encode(EventBuilder.error(str(e)))
        yield encoder.encode(EventBuilder.finish(FinishReason.ERROR))
        yield encoder.done()

    except Exception:
        # Unexpected errors - log and send generic error to client
        logger.exception("Unexpected error in stream processing")
        if state.current_text_id:
            yield encoder.encode(EventBuilder.text_end(state.current_text_id))
        yield encoder.encode(
            EventBuilder.error("An error occurred processing your request.")
        )
        yield encoder.encode(EventBuilder.finish(FinishReason.ERROR))
        yield encoder.done()
