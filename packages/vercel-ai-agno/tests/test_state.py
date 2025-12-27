"""Tests for stream state management."""

from vercel_ai.state import MAX_COMPLETED_TOOL_CALLS, AgentStackEntry, StreamState


class TestStreamState:
    """Tests for StreamState class."""

    def test_initial_state(self):
        """Verify initial state values."""
        state = StreamState()

        assert state.message_id.startswith("msg_")
        assert state.current_text_id is None
        assert state.current_reasoning_id is None
        assert len(state.active_tool_calls) == 0
        assert state.current_step == 0
        assert state.step_started is False
        assert state.message_started is False
        assert state.message_finished is False
        assert state.current_agent is None
        assert len(state.agent_stack) == 0

    def test_new_text_id(self):
        """Generate new text block ID."""
        state = StreamState()
        text_id = state.new_text_id()

        assert text_id.startswith("text_")
        assert state.current_text_id == text_id

    def test_new_reasoning_id(self):
        """Generate new reasoning block ID."""
        state = StreamState()
        reasoning_id = state.new_reasoning_id()

        assert reasoning_id.startswith("reasoning_")
        assert state.current_reasoning_id == reasoning_id

    def test_close_text(self):
        """Close text block returns ID and clears state."""
        state = StreamState()
        text_id = state.new_text_id()

        closed_id = state.close_text()
        assert closed_id == text_id
        assert state.current_text_id is None

        # Closing again returns None
        assert state.close_text() is None

    def test_close_reasoning(self):
        """Close reasoning block returns ID and clears state."""
        state = StreamState()
        reasoning_id = state.new_reasoning_id()

        closed_id = state.close_reasoning()
        assert closed_id == reasoning_id
        assert state.current_reasoning_id is None

    def test_reset(self):
        """Reset clears all state."""
        state = StreamState()
        state.new_text_id()
        state.new_reasoning_id()
        state.active_tool_calls.add("call_1")
        state.mark_tool_completed("call_2")
        state.step_started = True
        state.message_started = True

        old_message_id = state.message_id
        state.reset()

        assert state.message_id != old_message_id
        assert state.current_text_id is None
        assert state.current_reasoning_id is None
        assert len(state.active_tool_calls) == 0
        assert not state.is_tool_completed("call_2")
        assert state.step_started is False
        assert state.message_started is False


class TestAgentStack:
    """Tests for agent stack management."""

    def test_push_agent(self):
        """Push agent onto stack."""
        state = StreamState()
        entry = AgentStackEntry(
            agent_id="agent_1",
            agent_name="Test Agent",
            role="leader",
        )

        state.push_agent(entry)

        assert state.current_agent == entry
        assert len(state.agent_stack) == 1

    def test_push_multiple_agents(self):
        """Push multiple agents maintains stack order."""
        state = StreamState()
        leader = AgentStackEntry("leader_1", "Leader", "leader")
        member = AgentStackEntry("member_1", "Member", "member")

        state.push_agent(leader)
        state.push_agent(member)

        assert state.current_agent == member
        assert len(state.agent_stack) == 2

    def test_pop_agent(self):
        """Pop agent returns entry and updates current."""
        state = StreamState()
        leader = AgentStackEntry("leader_1", "Leader", "leader")
        member = AgentStackEntry("member_1", "Member", "member")

        state.push_agent(leader)
        state.push_agent(member)

        popped = state.pop_agent()

        assert popped == member
        assert state.current_agent == leader
        assert len(state.agent_stack) == 1

    def test_pop_empty_stack(self):
        """Pop from empty stack returns None."""
        state = StreamState()
        result = state.pop_agent()

        assert result is None
        assert state.current_agent is None

    def test_pop_last_agent(self):
        """Pop last agent clears current_agent."""
        state = StreamState()
        entry = AgentStackEntry("agent_1", "Agent", "leader")

        state.push_agent(entry)
        state.pop_agent()

        assert state.current_agent is None
        assert len(state.agent_stack) == 0


class TestToolCallTracking:
    """Tests for tool call tracking with bounded memory."""

    def test_mark_tool_completed(self):
        """Mark tool as completed."""
        state = StreamState()
        state.mark_tool_completed("call_1")

        assert state.is_tool_completed("call_1")
        assert not state.is_tool_completed("call_2")

    def test_completed_tool_calls_property(self):
        """Get completed tool calls as set."""
        state = StreamState()
        state.mark_tool_completed("call_1")
        state.mark_tool_completed("call_2")

        completed = state.completed_tool_calls
        assert "call_1" in completed
        assert "call_2" in completed

    def test_bounded_tool_call_memory(self):
        """Tool call tracking is bounded to prevent memory leaks."""
        state = StreamState()

        # Add more than the max
        for i in range(MAX_COMPLETED_TOOL_CALLS + 100):
            state.mark_tool_completed(f"call_{i}")

        # Oldest entries should be evicted
        assert not state.is_tool_completed("call_0")
        assert not state.is_tool_completed("call_99")

        # Recent entries should still be present
        assert state.is_tool_completed(f"call_{MAX_COMPLETED_TOOL_CALLS + 99}")

    def test_delegation_tool_tracking(self):
        """Track delegation tool calls separately."""
        state = StreamState()
        state.delegation_tool_call_ids.add("delegation_1")

        assert "delegation_1" in state.delegation_tool_call_ids
        assert "other" not in state.delegation_tool_call_ids


class TestAgentStackEntry:
    """Tests for AgentStackEntry dataclass."""

    def test_minimal_entry(self):
        """Create entry with minimal fields."""
        entry = AgentStackEntry(
            agent_id="agent_1",
            agent_name="Test",
            role="leader",
        )

        assert entry.agent_id == "agent_1"
        assert entry.agent_name == "Test"
        assert entry.role == "leader"
        assert entry.run_id is None
        assert entry.team_id is None

    def test_full_entry(self):
        """Create entry with all fields."""
        entry = AgentStackEntry(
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

        assert entry.run_id == "run_123"
        assert entry.parent_run_id == "run_parent"
        assert entry.team_id == "team_1"
        assert entry.team_name == "Test Team"
        assert entry.model == "gpt-4o"
        assert entry.model_provider == "openai"
