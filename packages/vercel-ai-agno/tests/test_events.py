"""Tests for event builders."""

from vercel_ai.events import EventBuilder, convert_agno_metrics_to_ai_sdk_usage
from vercel_ai.types import AgentContext, DelegationInfo, FinishReason


class TestEventBuilder:
    """Tests for EventBuilder static methods."""

    def test_start_event(self):
        """Build start event."""
        event = EventBuilder.start("msg_123")

        assert event["type"] == "start"
        assert event["messageId"] == "msg_123"

    def test_finish_event_default(self):
        """Build finish event with defaults."""
        event = EventBuilder.finish()

        assert event["type"] == "finish"
        assert event["finishReason"] == "stop"
        assert "messageMetadata" not in event

    def test_finish_event_with_reason(self):
        """Build finish event with custom reason."""
        event = EventBuilder.finish(FinishReason.TOOL_CALLS)

        assert event["finishReason"] == "tool-calls"

    def test_finish_event_with_metadata(self):
        """Build finish event with metadata."""
        metadata = {"usage": {"inputTokens": 10}}
        event = EventBuilder.finish(message_metadata=metadata)

        assert event["messageMetadata"] == metadata

    def test_text_events(self):
        """Build text lifecycle events."""
        start = EventBuilder.text_start("text_1")
        delta = EventBuilder.text_delta("text_1", "Hello")
        end = EventBuilder.text_end("text_1")

        assert start == {"type": "text-start", "id": "text_1"}
        assert delta == {"type": "text-delta", "id": "text_1", "delta": "Hello"}
        assert end == {"type": "text-end", "id": "text_1"}

    def test_reasoning_events(self):
        """Build reasoning lifecycle events."""
        start = EventBuilder.reasoning_start("r_1")
        delta = EventBuilder.reasoning_delta("r_1", "Thinking...")
        end = EventBuilder.reasoning_end("r_1")

        assert start == {"type": "reasoning-start", "id": "r_1"}
        assert delta == {"type": "reasoning-delta", "id": "r_1", "delta": "Thinking..."}
        assert end == {"type": "reasoning-end", "id": "r_1"}

    def test_tool_input_events(self):
        """Build tool input events."""
        start = EventBuilder.tool_input_start("call_1", "get_weather")
        available = EventBuilder.tool_input_available(
            "call_1", "get_weather", {"city": "NYC"}
        )

        assert start["type"] == "tool-input-start"
        assert start["toolCallId"] == "call_1"
        assert start["toolName"] == "get_weather"

        assert available["type"] == "tool-input-available"
        assert available["input"] == {"city": "NYC"}

    def test_tool_output_event_dict(self):
        """Build tool output event with dict result."""
        event = EventBuilder.tool_output_available("call_1", {"temp": 72})

        assert event["type"] == "tool-output-available"
        assert event["toolCallId"] == "call_1"
        assert event["output"] == '{"temp": 72}'

    def test_tool_output_event_string(self):
        """Build tool output event with string result."""
        event = EventBuilder.tool_output_available("call_1", "Success")

        assert event["output"] == "Success"

    def test_source_url_event(self):
        """Build source URL event."""
        event = EventBuilder.source_url("src_1", "https://example.com", "Example")

        assert event["type"] == "source-url"
        assert event["sourceId"] == "src_1"
        assert event["url"] == "https://example.com"
        assert event["title"] == "Example"

    def test_error_event(self):
        """Build error event."""
        event = EventBuilder.error("Something went wrong")

        assert event["type"] == "error"
        assert event["errorText"] == "Something went wrong"

    def test_step_events(self):
        """Build step boundary events."""
        start = EventBuilder.start_step()
        finish = EventBuilder.finish_step()

        assert start == {"type": "start-step"}
        assert finish == {"type": "finish-step"}


class TestAgentEvents:
    """Tests for team orchestration events."""

    def test_agent_start_event(self):
        """Build agent-start event."""
        ctx = AgentContext(
            agent_id="agent_1",
            agent_name="Test Agent",
            role="leader",
            run_id="run_123",
        )

        event = EventBuilder.agent_start(ctx)

        assert event["type"] == "data-agent-start"
        assert event["data"]["agentId"] == "agent_1"
        assert event["data"]["agentName"] == "Test Agent"
        assert event["data"]["role"] == "leader"

    def test_agent_complete_event(self):
        """Build agent-complete event with usage."""
        ctx = AgentContext(
            agent_id="agent_1",
            agent_name="Test Agent",
            role="member",
        )
        usage = {"inputTokens": 100, "outputTokens": 50}

        event = EventBuilder.agent_complete(ctx, usage)

        assert event["type"] == "data-agent-complete"
        assert event["data"]["agentId"] == "agent_1"
        assert event["data"]["usage"] == usage

    def test_delegation_start_event(self):
        """Build delegation-start event."""
        info = DelegationInfo(
            from_agent_id="leader_1",
            from_agent_name="Leader",
            to_agents=[{"agentId": "member_1", "agentName": "Member"}],
            task_description="Research the topic",
        )

        event = EventBuilder.delegation_start(info)

        assert event["type"] == "data-delegation-start"
        assert event["data"]["fromAgentId"] == "leader_1"
        assert len(event["data"]["toAgents"]) == 1

    def test_agent_text_events(self):
        """Build agent-attributed text events."""
        start = EventBuilder.agent_text_start("a1", "Agent", "member", "t1")
        delta = EventBuilder.agent_text_delta("a1", "Agent", "member", "t1", "Hi")
        end = EventBuilder.agent_text_end("a1", "Agent", "member", "t1")

        assert start["type"] == "data-agent-text-start"
        assert start["data"]["agentId"] == "a1"

        assert delta["delta"] == "Hi"
        assert end["type"] == "data-agent-text-end"


class TestMetricsConversion:
    """Tests for metrics conversion."""

    def test_basic_token_conversion(self):
        """Convert basic token counts."""
        metrics = {
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        }

        result = convert_agno_metrics_to_ai_sdk_usage(metrics)

        assert result["inputTokens"] == 100
        assert result["outputTokens"] == 50
        assert result["totalTokens"] == 150

    def test_cache_tokens(self):
        """Convert cache token counts."""
        metrics = {
            "input_tokens": 100,
            "cache_read_tokens": 80,
            "cache_write_tokens": 20,
        }

        result = convert_agno_metrics_to_ai_sdk_usage(metrics)

        assert result["inputTokenDetails"]["cacheReadTokens"] == 80
        assert result["inputTokenDetails"]["cacheWriteTokens"] == 20

    def test_reasoning_tokens(self):
        """Convert reasoning token counts."""
        metrics = {
            "output_tokens": 100,
            "reasoning_tokens": 60,
        }

        result = convert_agno_metrics_to_ai_sdk_usage(metrics)

        assert result["outputTokenDetails"]["reasoningTokens"] == 60

    def test_raw_metadata(self):
        """Convert duration and cost to raw field."""
        metrics = {
            "duration": 1.5,
            "time_to_first_token": 0.2,
            "cost": 0.005,
        }

        result = convert_agno_metrics_to_ai_sdk_usage(metrics)

        assert result["raw"]["duration"] == 1.5
        assert result["raw"]["timeToFirstToken"] == 0.2
        assert result["raw"]["cost"] == 0.005

    def test_empty_metrics(self):
        """Handle empty metrics dict."""
        result = convert_agno_metrics_to_ai_sdk_usage({})
        assert result == {}

    def test_none_values_ignored(self):
        """None values are not included in output."""
        metrics = {
            "input_tokens": 100,
            "output_tokens": None,
        }

        result = convert_agno_metrics_to_ai_sdk_usage(metrics)

        assert "inputTokens" in result
        assert "outputTokens" not in result
