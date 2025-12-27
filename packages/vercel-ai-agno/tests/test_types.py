"""Tests for type definitions."""

from vercel_ai.types import (
    DELEGATION_TOOL_NAMES,
    AgentContext,
    DelegationInfo,
    DelegationToolName,
    EventType,
    FinishReason,
    ReasoningPart,
    TextPart,
    ToolPart,
    ToolState,
    UIMessage,
)


class TestEnums:
    """Tests for enum types."""

    def test_event_type_values(self):
        """Verify event type string values."""
        assert EventType.START.value == "start"
        assert EventType.TEXT_DELTA.value == "text-delta"
        assert EventType.TOOL_INPUT_AVAILABLE.value == "tool-input-available"

    def test_finish_reason_values(self):
        """Verify finish reason string values."""
        assert FinishReason.STOP.value == "stop"
        assert FinishReason.TOOL_CALLS.value == "tool-calls"
        assert FinishReason.ERROR.value == "error"

    def test_tool_state_values(self):
        """Verify tool state string values."""
        assert ToolState.INPUT_AVAILABLE.value == "input-available"
        assert ToolState.OUTPUT_AVAILABLE.value == "output-available"

    def test_delegation_tool_names(self):
        """Verify delegation tool names set."""
        assert "delegate_task_to_members" in DELEGATION_TOOL_NAMES
        assert "delegate_task_to_member" in DELEGATION_TOOL_NAMES
        assert len(DELEGATION_TOOL_NAMES) == 2

    def test_delegation_tool_name_enum(self):
        """Verify delegation tool name enum."""
        assert (
            DelegationToolName.DELEGATE_TO_MEMBERS.value == "delegate_task_to_members"
        )


class TestParts:
    """Tests for message parts."""

    def test_text_part(self):
        """Test TextPart serialization."""
        part = TextPart(text="Hello", state="done")
        d = part.to_dict()

        assert d["type"] == "text"
        assert d["text"] == "Hello"
        assert d["state"] == "done"

    def test_reasoning_part(self):
        """Test ReasoningPart serialization."""
        part = ReasoningPart(text="Thinking...")
        d = part.to_dict()

        assert d["type"] == "reasoning"
        assert d["text"] == "Thinking..."

    def test_tool_part_input(self):
        """Test ToolPart with input only."""
        part = ToolPart(
            toolName="get_weather",
            toolCallId="call_123",
            state="input-available",
            input={"city": "NYC"},
        )
        d = part.to_dict()

        assert d["type"] == "tool-get_weather"
        assert d["toolCallId"] == "call_123"
        assert d["state"] == "input-available"
        assert d["input"] == {"city": "NYC"}
        assert "output" not in d

    def test_tool_part_output(self):
        """Test ToolPart with output."""
        part = ToolPart(
            toolName="get_weather",
            toolCallId="call_123",
            state="output-available",
            input={"city": "NYC"},
            output={"temp": 72},
        )
        d = part.to_dict()

        assert d["state"] == "output-available"
        assert d["output"] == {"temp": 72}


class TestUIMessage:
    """Tests for UIMessage."""

    def test_basic_message(self):
        """Test basic message serialization."""
        msg = UIMessage(
            id="msg_1",
            role="assistant",
            parts=[TextPart(text="Hello")],
        )
        d = msg.to_dict()

        assert d["id"] == "msg_1"
        assert d["role"] == "assistant"
        assert len(d["parts"]) == 1
        assert d["parts"][0]["type"] == "text"

    def test_message_with_metadata(self):
        """Test message with metadata."""
        msg = UIMessage(
            id="msg_1",
            role="assistant",
            parts=[],
            metadata={"usage": {"tokens": 100}},
        )
        d = msg.to_dict()

        assert d["metadata"]["usage"]["tokens"] == 100


class TestAgentContext:
    """Tests for AgentContext."""

    def test_minimal_context(self):
        """Test minimal context."""
        ctx = AgentContext(
            agent_id="agent_1",
            agent_name="Test",
            role="leader",
        )
        d = ctx.to_dict()

        assert d["agentId"] == "agent_1"
        assert d["agentName"] == "Test"
        assert d["role"] == "leader"
        assert d["runId"] is None

    def test_full_context(self):
        """Test context with all fields."""
        ctx = AgentContext(
            agent_id="agent_1",
            agent_name="Test Agent",
            role="member",
            run_id="run_123",
            parent_run_id="run_parent",
            team_id="team_1",
            team_name="Test Team",
            model="gpt-4o",
            model_provider="openai",
        )
        d = ctx.to_dict()

        assert d["model"] == "gpt-4o"
        assert d["modelProvider"] == "openai"
        assert d["teamId"] == "team_1"


class TestDelegationInfo:
    """Tests for DelegationInfo."""

    def test_delegation_info(self):
        """Test delegation info serialization."""
        info = DelegationInfo(
            from_agent_id="leader_1",
            from_agent_name="Leader",
            to_agents=[
                {"agentId": "member_1", "agentName": "Researcher"},
                {"agentId": "member_2", "agentName": "Writer"},
            ],
            task_description="Research and write about AI",
            run_id="run_123",
        )
        d = info.to_dict()

        assert d["fromAgentId"] == "leader_1"
        assert d["fromAgentName"] == "Leader"
        assert len(d["toAgents"]) == 2
        assert d["taskDescription"] == "Research and write about AI"
        assert d["runId"] == "run_123"
