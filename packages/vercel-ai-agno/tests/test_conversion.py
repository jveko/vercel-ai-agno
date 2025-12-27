"""Tests for message conversion utilities."""

from vercel_ai.types import ToolState
from vercel_ai.utils import (
    _extract_text_content,
    convert_agno_runs_to_vercel_messages,
    convert_messages,
)


class TestConvertMessages:
    """Tests for convert_messages function."""

    def test_simple_text_message(self):
        """Convert a simple text message."""
        messages = [{"role": "user", "content": "Hello, world!"}]
        result = convert_messages(messages)

        assert len(result) == 1
        assert result[0].role == "user"
        assert result[0].content == "Hello, world!"

    def test_multiple_messages(self):
        """Convert multiple messages."""
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
            {"role": "user", "content": "How are you?"},
        ]
        result = convert_messages(messages)

        assert len(result) == 3
        assert result[0].content == "Hello"
        assert result[1].content == "Hi there!"
        assert result[2].content == "How are you?"

    def test_parts_based_message(self):
        """Convert a v6 parts-based message."""
        messages = [
            {
                "role": "user",
                "parts": [
                    {"type": "text", "text": "Part 1"},
                    {"type": "text", "text": "Part 2"},
                ],
            }
        ]
        result = convert_messages(messages)

        assert len(result) == 1
        assert result[0].content == "Part 1 Part 2"

    def test_multipart_content_list(self):
        """Convert multi-part content as list."""
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "First"},
                    {"type": "image", "url": "..."},  # Should be ignored
                    {"type": "text", "text": "Second"},
                ],
            }
        ]
        result = convert_messages(messages)

        assert len(result) == 1
        assert result[0].content == "First Second"

    def test_tool_invocation_result(self):
        """Convert tool invocation results."""
        messages = [
            {
                "role": "assistant",
                "content": "Let me check",
                "toolInvocations": [
                    {
                        "state": "result",
                        "toolName": "get_weather",
                        "result": {"temp": 72},
                    }
                ],
            }
        ]
        result = convert_messages(messages)

        assert len(result) == 2
        assert result[0].content == "Let me check"
        assert "get_weather" in result[1].content
        assert "72" in result[1].content

    def test_empty_messages(self):
        """Handle empty message list."""
        result = convert_messages([])
        assert result == []

    def test_message_without_content(self):
        """Handle message without content field."""
        messages = [{"role": "user"}]
        result = convert_messages(messages)
        assert result == []


class TestExtractTextContent:
    """Tests for _extract_text_content helper."""

    def test_string_content(self):
        """Extract from string content."""
        result = _extract_text_content("Hello", None)
        assert result == "Hello"

    def test_parts_content(self):
        """Extract from parts array."""
        parts = [{"type": "text", "text": "Hello"}]
        result = _extract_text_content(None, parts)
        assert result == "Hello"

    def test_parts_override_content(self):
        """Parts take precedence over content."""
        parts = [{"type": "text", "text": "From parts"}]
        result = _extract_text_content("From content", parts)
        assert result == "From parts"

    def test_empty_parts(self):
        """Handle empty parts array."""
        result = _extract_text_content(None, [])
        assert result is None

    def test_no_text_parts(self):
        """Handle parts with no text type."""
        parts = [{"type": "image", "url": "..."}]
        result = _extract_text_content(None, parts)
        assert result is None


class TestConvertAgnoRunsToVercelMessages:
    """Tests for convert_agno_runs_to_vercel_messages function."""

    def test_simple_run(self):
        """Convert a simple run with user and assistant messages."""
        runs = [
            {
                "messages": [
                    {"role": "user", "content": "Hello", "id": "msg1"},
                    {"role": "assistant", "content": "Hi!", "id": "msg2"},
                ],
                "tools": [],
            }
        ]
        result = convert_agno_runs_to_vercel_messages(runs)

        assert len(result) == 2

        # User message
        assert result[0]["role"] == "user"
        assert result[0]["id"] == "msg1"
        assert result[0]["parts"][0]["type"] == "text"
        assert result[0]["parts"][0]["text"] == "Hello"

        # Assistant message
        assert result[1]["role"] == "assistant"
        assert result[1]["id"] == "msg2"
        # First part is step-start
        assert result[1]["parts"][0]["type"] == "step-start"
        # Second part is text
        assert result[1]["parts"][1]["type"] == "text"
        assert result[1]["parts"][1]["text"] == "Hi!"

    def test_run_with_reasoning(self):
        """Convert a run with reasoning content."""
        runs = [
            {
                "messages": [
                    {
                        "role": "assistant",
                        "content": "The answer is 4",
                        "reasoning_content": "Let me think... 2+2=4",
                        "id": "msg1",
                    }
                ],
                "tools": [],
            }
        ]
        result = convert_agno_runs_to_vercel_messages(runs)

        assert len(result) == 1
        parts = result[0]["parts"]

        # Find reasoning and text parts
        reasoning = next(p for p in parts if p.get("type") == "reasoning")
        text = next(p for p in parts if p.get("type") == "text")

        assert reasoning["text"] == "Let me think... 2+2=4"
        assert text["text"] == "The answer is 4"

    def test_run_with_tool_calls(self):
        """Convert a run with tool calls."""
        runs = [
            {
                "messages": [
                    {
                        "role": "assistant",
                        "content": "",
                        "id": "msg1",
                        "tool_calls": [
                            {
                                "id": "call_123",
                                "function": {
                                    "name": "get_weather",
                                    "arguments": '{"city": "NYC"}',
                                },
                            }
                        ],
                    }
                ],
                "tools": [
                    {
                        "tool_call_id": "call_123",
                        "result": {"temp": 72, "condition": "sunny"},
                    }
                ],
            }
        ]
        result = convert_agno_runs_to_vercel_messages(runs)

        assert len(result) == 1
        parts = result[0]["parts"]

        # Find tool part
        tool_part = next(p for p in parts if p.get("type") == "tool-get_weather")

        assert tool_part["toolCallId"] == "call_123"
        assert tool_part["state"] == ToolState.OUTPUT_AVAILABLE.value
        assert tool_part["input"] == {"city": "NYC"}
        assert tool_part["output"]["temp"] == 72

    def test_empty_runs(self):
        """Handle empty runs list."""
        result = convert_agno_runs_to_vercel_messages([])
        assert result == []

    def test_system_message(self):
        """Convert system messages."""
        runs = [
            {
                "messages": [
                    {"role": "system", "content": "You are helpful", "id": "sys1"}
                ],
                "tools": [],
            }
        ]
        result = convert_agno_runs_to_vercel_messages(runs)

        assert len(result) == 1
        assert result[0]["role"] == "system"
        assert result[0]["parts"][0]["text"] == "You are helpful"
