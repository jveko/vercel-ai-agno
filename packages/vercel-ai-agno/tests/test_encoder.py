"""Tests for SSE encoder."""

import json

from vercel_ai.encoder import SSEEncoder


class TestSSEEncoder:
    """Tests for SSEEncoder class."""

    def test_encode_simple_event(self):
        """Encode a simple event."""
        encoder = SSEEncoder()
        event = {"type": "text-delta", "delta": "Hello"}

        result = encoder.encode(event)

        assert result == b'data: {"type": "text-delta", "delta": "Hello"}\n\n'

    def test_encode_complex_event(self):
        """Encode an event with nested data."""
        encoder = SSEEncoder()
        event = {
            "type": "tool-input-available",
            "toolCallId": "call_123",
            "toolName": "get_weather",
            "input": {"city": "NYC", "units": "fahrenheit"},
        }

        result = encoder.encode(event)
        decoded = result.decode("utf-8")

        # Verify it's valid SSE format
        assert decoded.startswith("data: ")
        assert decoded.endswith("\n\n")

        # Verify JSON is valid
        json_str = decoded[6:-2]  # Remove "data: " and "\n\n"
        parsed = json.loads(json_str)
        assert parsed["type"] == "tool-input-available"
        assert parsed["input"]["city"] == "NYC"

    def test_encode_event_with_unicode(self):
        """Encode an event with unicode characters."""
        encoder = SSEEncoder()
        event = {"type": "text-delta", "delta": "Hello 世界 🌍"}

        result = encoder.encode(event)
        decoded = result.decode("utf-8")

        assert "世界" in decoded
        assert "🌍" in decoded

    def test_done_marker(self):
        """Generate the done marker."""
        encoder = SSEEncoder()
        result = encoder.done()

        assert result == b"data: [DONE]\n\n"

    def test_encoder_is_stateless(self):
        """Encoder maintains no state between calls."""
        encoder = SSEEncoder()

        result1 = encoder.encode({"type": "first"})
        result2 = encoder.encode({"type": "second"})

        assert b'"type": "first"' in result1
        assert b'"type": "second"' in result2

    def test_static_method_usage(self):
        """Methods can be called statically."""
        result = SSEEncoder.encode({"type": "test"})
        assert b"test" in result

        done = SSEEncoder.done()
        assert done == b"data: [DONE]\n\n"
