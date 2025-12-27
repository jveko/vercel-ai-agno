"""Event builders for Vercel AI SDK stream protocol."""

from __future__ import annotations

import json
from typing import Any

from .types import AgentContext, DataEventType, DelegationInfo, EventType, FinishReason


def convert_agno_metrics_to_ai_sdk_usage(metrics: dict[str, Any]) -> dict[str, Any]:
    """
    Convert Agno metrics to AI SDK v6 LanguageModelUsage format.

    Agno fields:
    - input_tokens, output_tokens, total_tokens
    - reasoning_tokens, cache_read_tokens, cache_write_tokens
    - audio_input_tokens, audio_output_tokens, audio_total_tokens
    - duration, time_to_first_token, cost

    AI SDK v6 format:
    - inputTokens, outputTokens, totalTokens
    - inputTokenDetails: {cacheReadTokens, cacheWriteTokens}
    - outputTokenDetails: {reasoningTokens, textTokens}
    """
    usage: dict[str, Any] = {}

    if metrics.get("input_tokens") is not None:
        usage["inputTokens"] = metrics["input_tokens"]
    if metrics.get("output_tokens") is not None:
        usage["outputTokens"] = metrics["output_tokens"]
    if metrics.get("total_tokens") is not None:
        usage["totalTokens"] = metrics["total_tokens"]

    input_details: dict[str, Any] = {}
    if metrics.get("cache_read_tokens") is not None:
        input_details["cacheReadTokens"] = metrics["cache_read_tokens"]
    if metrics.get("cache_write_tokens") is not None:
        input_details["cacheWriteTokens"] = metrics["cache_write_tokens"]
    if input_details:
        usage["inputTokenDetails"] = input_details

    output_details: dict[str, Any] = {}
    if metrics.get("reasoning_tokens") is not None:
        output_details["reasoningTokens"] = metrics["reasoning_tokens"]
    if output_details:
        usage["outputTokenDetails"] = output_details

    raw: dict[str, Any] = {}
    if metrics.get("duration") is not None:
        raw["duration"] = metrics["duration"]
    if metrics.get("time_to_first_token") is not None:
        raw["timeToFirstToken"] = metrics["time_to_first_token"]
    if metrics.get("cost") is not None:
        raw["cost"] = metrics["cost"]
    if metrics.get("audio_input_tokens") is not None:
        raw["audioInputTokens"] = metrics["audio_input_tokens"]
    if metrics.get("audio_output_tokens") is not None:
        raw["audioOutputTokens"] = metrics["audio_output_tokens"]
    if raw:
        usage["raw"] = raw

    return usage


class EventBuilder:
    """Builds properly formatted Vercel AI SDK events."""

    @staticmethod
    def start(message_id: str) -> dict[str, Any]:
        return {"type": EventType.START.value, "messageId": message_id}

    @staticmethod
    def finish(
        reason: FinishReason = FinishReason.STOP,
        message_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event: dict[str, Any] = {
            "type": EventType.FINISH.value,
            "finishReason": reason.value,
        }
        if message_metadata:
            event["messageMetadata"] = message_metadata
        return event

    @staticmethod
    def start_step() -> dict[str, Any]:
        return {"type": EventType.START_STEP.value}

    @staticmethod
    def finish_step() -> dict[str, Any]:
        return {"type": EventType.FINISH_STEP.value}

    @staticmethod
    def text_start(text_id: str) -> dict[str, Any]:
        return {"type": EventType.TEXT_START.value, "id": text_id}

    @staticmethod
    def text_delta(text_id: str, delta: str) -> dict[str, Any]:
        return {"type": EventType.TEXT_DELTA.value, "id": text_id, "delta": delta}

    @staticmethod
    def text_end(text_id: str) -> dict[str, Any]:
        return {"type": EventType.TEXT_END.value, "id": text_id}

    @staticmethod
    def reasoning_start(reasoning_id: str) -> dict[str, Any]:
        return {"type": EventType.REASONING_START.value, "id": reasoning_id}

    @staticmethod
    def reasoning_delta(reasoning_id: str, delta: str) -> dict[str, Any]:
        return {
            "type": EventType.REASONING_DELTA.value,
            "id": reasoning_id,
            "delta": delta,
        }

    @staticmethod
    def reasoning_end(reasoning_id: str) -> dict[str, Any]:
        return {"type": EventType.REASONING_END.value, "id": reasoning_id}

    @staticmethod
    def tool_input_start(tool_call_id: str, tool_name: str) -> dict[str, Any]:
        return {
            "type": EventType.TOOL_INPUT_START.value,
            "toolCallId": tool_call_id,
            "toolName": tool_name,
        }

    @staticmethod
    def tool_input_delta(tool_call_id: str, input_delta: str) -> dict[str, Any]:
        return {
            "type": EventType.TOOL_INPUT_DELTA.value,
            "toolCallId": tool_call_id,
            "inputTextDelta": input_delta,
        }

    @staticmethod
    def tool_input_available(
        tool_call_id: str, tool_name: str, tool_input: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "type": EventType.TOOL_INPUT_AVAILABLE.value,
            "toolCallId": tool_call_id,
            "toolName": tool_name,
            "input": tool_input,
        }

    @staticmethod
    def tool_output_available(tool_call_id: str, output: Any) -> dict[str, Any]:
        if isinstance(output, str):
            output_str = output
        else:
            try:
                output_str = json.dumps(output)
            except (TypeError, ValueError):
                output_str = str(output)
        return {
            "type": EventType.TOOL_OUTPUT_AVAILABLE.value,
            "toolCallId": tool_call_id,
            "output": output_str,
        }

    @staticmethod
    def source_url(
        source_id: str, url: str, title: str | None = None
    ) -> dict[str, Any]:
        event: dict[str, Any] = {
            "type": EventType.SOURCE_URL.value,
            "sourceId": source_id,
            "url": url,
        }
        if title:
            event["title"] = title
        return event

    @staticmethod
    def source_document(
        source_id: str,
        media_type: str,
        title: str | None = None,
        content: str | None = None,
    ) -> dict[str, Any]:
        event: dict[str, Any] = {
            "type": EventType.SOURCE_DOCUMENT.value,
            "sourceId": source_id,
            "mediaType": media_type,
        }
        if title:
            event["title"] = title
        if content:
            event["content"] = content
        return event

    @staticmethod
    def file(url: str, media_type: str, filename: str | None = None) -> dict[str, Any]:
        event: dict[str, Any] = {
            "type": EventType.FILE.value,
            "url": url,
            "mediaType": media_type,
        }
        if filename:
            event["filename"] = filename
        return event

    @staticmethod
    def data(
        data_type: str,
        data: dict[str, Any],
        data_id: str | None = None,
        transient: bool = False,
    ) -> dict[str, Any]:
        event: dict[str, Any] = {"type": f"data-{data_type}", "data": data}
        if data_id:
            event["id"] = data_id
        if transient:
            event["transient"] = True
        return event

    @staticmethod
    def error(error_text: str) -> dict[str, Any]:
        return {"type": EventType.ERROR.value, "errorText": error_text}

    @staticmethod
    def usage(
        metrics: dict[str, Any], convert_to_ai_sdk: bool = True
    ) -> dict[str, Any]:
        """
        Emit usage/metrics data as a custom data event.

        Args:
            metrics: Agno metrics dict (input_tokens, output_tokens, etc.)
            convert_to_ai_sdk: If True, convert to AI SDK v6 LanguageModelUsage format

        Returns:
            Data event with usage information
        """
        if convert_to_ai_sdk:
            usage_data = convert_agno_metrics_to_ai_sdk_usage(metrics)
        else:
            usage_data = metrics
        return {"type": "data-usage", "data": usage_data}

    @staticmethod
    def usage_as_metadata(metrics: dict[str, Any]) -> dict[str, Any]:
        """
        Convert Agno metrics to AI SDK v6 usage format for messageMetadata.

        Use this with EventBuilder.finish(message_metadata={"usage": ...})
        """
        return convert_agno_metrics_to_ai_sdk_usage(metrics)

    # Team Orchestration Events

    @staticmethod
    def agent_start(ctx: AgentContext) -> dict[str, Any]:
        """Emit agent-start event when an agent begins working."""
        return {
            "type": f"data-{DataEventType.AGENT_START.value}",
            "data": ctx.to_dict(),
        }

    @staticmethod
    def agent_complete(
        ctx: AgentContext, usage: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Emit agent-complete event when an agent finishes working."""
        data: dict[str, Any] = {
            "agentId": ctx.agent_id,
            "agentName": ctx.agent_name,
            "role": ctx.role,
            "runId": ctx.run_id,
        }
        if usage:
            data["usage"] = usage
        return {
            "type": f"data-{DataEventType.AGENT_COMPLETE.value}",
            "data": data,
        }

    @staticmethod
    def delegation_start(info: DelegationInfo) -> dict[str, Any]:
        """Emit delegation-start event when team leader delegates to members."""
        return {
            "type": f"data-{DataEventType.DELEGATION_START.value}",
            "data": info.to_dict(),
        }

    @staticmethod
    def delegation_complete(info: DelegationInfo) -> dict[str, Any]:
        """Emit delegation-complete event when all delegated members complete."""
        return {
            "type": f"data-{DataEventType.DELEGATION_COMPLETE.value}",
            "data": {
                "fromAgentId": info.from_agent_id,
                "fromAgentName": info.from_agent_name,
                "toAgents": info.to_agents,
                "runId": info.run_id,
            },
        }

    # Agent-attributed content events
    # These mirror standard events but include agent context in "data" field

    @staticmethod
    def _agent_data(agent_id: str, agent_name: str, role: str) -> dict[str, str]:
        """Helper to build agent attribution data."""
        return {"agentId": agent_id, "agentName": agent_name, "role": role}

    # Reasoning events with agent attribution

    @staticmethod
    def agent_reasoning_start(
        agent_id: str, agent_name: str, role: str, reasoning_id: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_REASONING_START.value}",
            "id": reasoning_id,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    @staticmethod
    def agent_reasoning_delta(
        agent_id: str, agent_name: str, role: str, reasoning_id: str, delta: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_REASONING_DELTA.value}",
            "id": reasoning_id,
            "delta": delta,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    @staticmethod
    def agent_reasoning_end(
        agent_id: str, agent_name: str, role: str, reasoning_id: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_REASONING_END.value}",
            "id": reasoning_id,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    # Text events with agent attribution

    @staticmethod
    def agent_text_start(
        agent_id: str, agent_name: str, role: str, text_id: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_TEXT_START.value}",
            "id": text_id,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    @staticmethod
    def agent_text_delta(
        agent_id: str, agent_name: str, role: str, text_id: str, delta: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_TEXT_DELTA.value}",
            "id": text_id,
            "delta": delta,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    @staticmethod
    def agent_text_end(
        agent_id: str, agent_name: str, role: str, text_id: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_TEXT_END.value}",
            "id": text_id,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    # Tool events with agent attribution

    @staticmethod
    def agent_tool_input_start(
        agent_id: str, agent_name: str, role: str, tool_call_id: str, tool_name: str
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_TOOL_INPUT_START.value}",
            "toolCallId": tool_call_id,
            "toolName": tool_name,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    @staticmethod
    def agent_tool_input_available(
        agent_id: str,
        agent_name: str,
        role: str,
        tool_call_id: str,
        tool_name: str,
        tool_input: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "type": f"data-{DataEventType.AGENT_TOOL_INPUT_AVAILABLE.value}",
            "toolCallId": tool_call_id,
            "toolName": tool_name,
            "input": tool_input,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }

    @staticmethod
    def agent_tool_output_available(
        agent_id: str, agent_name: str, role: str, tool_call_id: str, output: Any
    ) -> dict[str, Any]:
        if isinstance(output, str):
            output_str = output
        else:
            try:
                output_str = json.dumps(output)
            except (TypeError, ValueError):
                output_str = str(output)
        return {
            "type": f"data-{DataEventType.AGENT_TOOL_OUTPUT_AVAILABLE.value}",
            "toolCallId": tool_call_id,
            "output": output_str,
            "data": EventBuilder._agent_data(agent_id, agent_name, role),
        }
