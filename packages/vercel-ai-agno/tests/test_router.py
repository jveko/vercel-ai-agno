"""Tests for router validation."""

import pytest
from pydantic import ValidationError

from vercel_ai.router import ChatRequest


class TestChatRequestValidation:
    """Tests for ChatRequest validation."""

    def test_valid_request(self):
        """Valid request passes validation."""
        request = ChatRequest(
            messages=[{"role": "user", "content": "Hello"}],
            session_id="session_123",
            user_id="user@example.com",
        )

        assert len(request.messages) == 1
        assert request.session_id == "session_123"

    def test_empty_messages_rejected(self):
        """Empty messages list is rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ChatRequest(messages=[])

        assert "too_short" in str(exc_info.value).lower()

    def test_too_many_messages_rejected(self):
        """More than 500 messages is rejected."""
        messages = [{"role": "user", "content": f"msg{i}"} for i in range(501)]

        with pytest.raises(ValidationError) as exc_info:
            ChatRequest(messages=messages)

        assert "too_long" in str(exc_info.value).lower()

    def test_valid_session_id_patterns(self):
        """Valid session ID patterns are accepted."""
        valid_ids = [
            "abc123",
            "session-123",
            "session_456",
            "ABC-xyz_123",
            "a" * 128,  # Max length
        ]

        for session_id in valid_ids:
            request = ChatRequest(
                messages=[{"role": "user", "content": "test"}],
                session_id=session_id,
            )
            assert request.session_id == session_id

    def test_invalid_session_id_patterns(self):
        """Invalid session ID patterns are rejected."""
        invalid_ids = [
            "session@123",  # Contains @
            "session.123",  # Contains .
            "session 123",  # Contains space
            "session/123",  # Contains /
            "a" * 129,  # Too long
        ]

        for session_id in invalid_ids:
            with pytest.raises(ValidationError):
                ChatRequest(
                    messages=[{"role": "user", "content": "test"}],
                    session_id=session_id,
                )

    def test_valid_user_id_patterns(self):
        """Valid user ID patterns are accepted."""
        valid_ids = [
            "user123",
            "user@example.com",
            "user.name",
            "user-name_123",
        ]

        for user_id in valid_ids:
            request = ChatRequest(
                messages=[{"role": "user", "content": "test"}],
                user_id=user_id,
            )
            assert request.user_id == user_id

    def test_invalid_user_id_patterns(self):
        """Invalid user ID patterns are rejected."""
        invalid_ids = [
            "user name",  # Contains space
            "user/name",  # Contains /
            "a" * 129,  # Too long
        ]

        for user_id in invalid_ids:
            with pytest.raises(ValidationError):
                ChatRequest(
                    messages=[{"role": "user", "content": "test"}],
                    user_id=user_id,
                )

    def test_message_content_length_validation(self):
        """Message content exceeding max length is rejected."""
        long_content = "x" * 100_001

        with pytest.raises(ValidationError) as exc_info:
            ChatRequest(
                messages=[{"role": "user", "content": long_content}],
            )

        assert "max length" in str(exc_info.value).lower()

    def test_optional_fields_default_to_none(self):
        """Optional fields default to None."""
        request = ChatRequest(
            messages=[{"role": "user", "content": "test"}],
        )

        assert request.session_id is None
        assert request.user_id is None
        assert request.agent_id is None
        assert request.team_id is None
