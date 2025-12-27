# Agent-Attributed Content Events Plan

## Overview

Add custom `data-agent-*` events that mirror all standard content events but include agent attribution. This allows the frontend to clearly identify which agent is producing content in team orchestration scenarios.

## Problem

Current events lack agent attribution:
```json
{"type": "reasoning-delta", "id": "...", "delta": "..."}     // Who is thinking?
{"type": "text-delta", "id": "...", "delta": "..."}          // Who is responding?
{"type": "tool-input-available", "toolCallId": "...", ...}   // Who is calling the tool?
```

## Solution

Emit parallel `data-agent-*` events with agent context for ALL content types.

## New Event Types

### Reasoning Events

| Standard Event | Agent-Attributed Event |
|----------------|------------------------|
| `reasoning-start` | `data-agent-reasoning-start` |
| `reasoning-delta` | `data-agent-reasoning-delta` |
| `reasoning-end` | `data-agent-reasoning-end` |

### Text Events

| Standard Event | Agent-Attributed Event |
|----------------|------------------------|
| `text-start` | `data-agent-text-start` |
| `text-delta` | `data-agent-text-delta` |
| `text-end` | `data-agent-text-end` |

### Tool Events

| Standard Event | Agent-Attributed Event |
|----------------|------------------------|
| `tool-input-start` | `data-agent-tool-input-start` |
| `tool-input-available` | `data-agent-tool-input-available` |
| `tool-output-available` | `data-agent-tool-output-available` |

## Event Payload Structures

### Reasoning Events

```json
// data-agent-reasoning-start
{
  "type": "data-agent-reasoning-start",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "id": "reasoning_abc"
  }
}

// data-agent-reasoning-delta
{
  "type": "data-agent-reasoning-delta",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "id": "reasoning_abc",
    "delta": "**Analyzing the problem...**"
  }
}

// data-agent-reasoning-end
{
  "type": "data-agent-reasoning-end",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "id": "reasoning_abc"
  }
}
```

### Text Events

```json
// data-agent-text-start
{
  "type": "data-agent-text-start",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "id": "text_def"
  }
}

// data-agent-text-delta
{
  "type": "data-agent-text-delta",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "id": "text_def",
    "delta": "Here are three Rust projects..."
  }
}

// data-agent-text-end
{
  "type": "data-agent-text-end",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "id": "text_def"
  }
}
```

### Tool Events

```json
// data-agent-tool-input-start
{
  "type": "data-agent-tool-input-start",
  "data": {
    "agentId": "research-team",
    "agentName": "Research Team",
    "role": "leader",
    "toolCallId": "call_abc",
    "toolName": "delegate_task_to_member"
  }
}

// data-agent-tool-input-available
{
  "type": "data-agent-tool-input-available",
  "data": {
    "agentId": "research-team",
    "agentName": "Research Team",
    "role": "leader",
    "toolCallId": "call_abc",
    "toolName": "delegate_task_to_member",
    "input": {"member_id": "researcher", "task": "Find 3 Rust projects..."}
  }
}

// data-agent-tool-output-available
{
  "type": "data-agent-tool-output-available",
  "data": {
    "agentId": "research-team",
    "agentName": "Research Team",
    "role": "leader",
    "toolCallId": "call_abc",
    "output": "Researcher completed the task..."
  }
}
```

## Implementation Details

### File Changes

| File | Changes |
|------|---------|
| `types.py` | Add 9 new `DataEventType` entries |
| `events.py` | Add 9 new event builder methods |
| `utils.py` | Update `_emit_reasoning()`, `_emit_content()`, `_emit_tool_start()`, `_emit_tool_complete()` |

### 1. types.py - Add Event Types

```python
class DataEventType(str, Enum):
    """Custom data event types for team orchestration."""

    # Existing
    AGENT_START = "agent-start"
    AGENT_COMPLETE = "agent-complete"
    DELEGATION_START = "delegation-start"
    DELEGATION_COMPLETE = "delegation-complete"
    
    # New: Agent-attributed reasoning events
    AGENT_REASONING_START = "agent-reasoning-start"
    AGENT_REASONING_DELTA = "agent-reasoning-delta"
    AGENT_REASONING_END = "agent-reasoning-end"
    
    # New: Agent-attributed text events
    AGENT_TEXT_START = "agent-text-start"
    AGENT_TEXT_DELTA = "agent-text-delta"
    AGENT_TEXT_END = "agent-text-end"
    
    # New: Agent-attributed tool events
    AGENT_TOOL_INPUT_START = "agent-tool-input-start"
    AGENT_TOOL_INPUT_AVAILABLE = "agent-tool-input-available"
    AGENT_TOOL_OUTPUT_AVAILABLE = "agent-tool-output-available"
```

### 2. events.py - Add Event Builders

```python
# Helper to get agent info dict
def _agent_info(agent_id: str, agent_name: str, role: str) -> dict[str, str]:
    return {"agentId": agent_id, "agentName": agent_name, "role": role}

# Reasoning events
@staticmethod
def agent_reasoning_start(
    agent_id: str, agent_name: str, role: str, reasoning_id: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_REASONING_START.value}",
        "data": {**_agent_info(agent_id, agent_name, role), "id": reasoning_id},
    }

@staticmethod
def agent_reasoning_delta(
    agent_id: str, agent_name: str, role: str, reasoning_id: str, delta: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_REASONING_DELTA.value}",
        "data": {**_agent_info(agent_id, agent_name, role), "id": reasoning_id, "delta": delta},
    }

@staticmethod
def agent_reasoning_end(
    agent_id: str, agent_name: str, role: str, reasoning_id: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_REASONING_END.value}",
        "data": {**_agent_info(agent_id, agent_name, role), "id": reasoning_id},
    }

# Text events
@staticmethod
def agent_text_start(
    agent_id: str, agent_name: str, role: str, text_id: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_TEXT_START.value}",
        "data": {**_agent_info(agent_id, agent_name, role), "id": text_id},
    }

@staticmethod
def agent_text_delta(
    agent_id: str, agent_name: str, role: str, text_id: str, delta: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_TEXT_DELTA.value}",
        "data": {**_agent_info(agent_id, agent_name, role), "id": text_id, "delta": delta},
    }

@staticmethod
def agent_text_end(
    agent_id: str, agent_name: str, role: str, text_id: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_TEXT_END.value}",
        "data": {**_agent_info(agent_id, agent_name, role), "id": text_id},
    }

# Tool events
@staticmethod
def agent_tool_input_start(
    agent_id: str, agent_name: str, role: str, tool_call_id: str, tool_name: str
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_TOOL_INPUT_START.value}",
        "data": {
            **_agent_info(agent_id, agent_name, role),
            "toolCallId": tool_call_id,
            "toolName": tool_name,
        },
    }

@staticmethod
def agent_tool_input_available(
    agent_id: str, agent_name: str, role: str,
    tool_call_id: str, tool_name: str, tool_input: dict[str, Any]
) -> dict[str, Any]:
    return {
        "type": f"data-{DataEventType.AGENT_TOOL_INPUT_AVAILABLE.value}",
        "data": {
            **_agent_info(agent_id, agent_name, role),
            "toolCallId": tool_call_id,
            "toolName": tool_name,
            "input": tool_input,
        },
    }

@staticmethod
def agent_tool_output_available(
    agent_id: str, agent_name: str, role: str, tool_call_id: str, output: Any
) -> dict[str, Any]:
    output_str = str(output) if not isinstance(output, str) else output
    return {
        "type": f"data-{DataEventType.AGENT_TOOL_OUTPUT_AVAILABLE.value}",
        "data": {
            **_agent_info(agent_id, agent_name, role),
            "toolCallId": tool_call_id,
            "output": output_str,
        },
    }
```

### 3. utils.py - Helper Function

Add a helper to get current agent info from state:

```python
def _get_current_agent_info(state: StreamState) -> tuple[str, str, str]:
    """Get (agent_id, agent_name, role) from current agent in state."""
    agent = state.current_agent
    if agent:
        return agent.agent_id, agent.agent_name, agent.role
    return "", "", "leader"
```

### 4. utils.py - Update Emit Functions

Update `_emit_reasoning()`:
```python
async def _emit_reasoning(...):
    agent_id, agent_name, role = _get_current_agent_info(state)
    
    if reasoning_id is None:
        reasoning_id = state.new_reasoning_id()
        yield encoder.encode(EventBuilder.reasoning_start(reasoning_id))
        yield encoder.encode(
            EventBuilder.agent_reasoning_start(agent_id, agent_name, role, reasoning_id)
        )

    yield encoder.encode(EventBuilder.reasoning_delta(reasoning_id, str(reasoning)))
    yield encoder.encode(
        EventBuilder.agent_reasoning_delta(agent_id, agent_name, role, reasoning_id, str(reasoning))
    )
```

Update text content emission in `_emit_content()`:
```python
# When starting text
yield encoder.encode(EventBuilder.text_start(text_id))
yield encoder.encode(
    EventBuilder.agent_text_start(agent_id, agent_name, role, text_id)
)

# When emitting delta
yield encoder.encode(EventBuilder.text_delta(text_id, str(content)))
yield encoder.encode(
    EventBuilder.agent_text_delta(agent_id, agent_name, role, text_id, str(content))
)
```

Update `_emit_tool_start()`:
```python
async def _emit_tool_start(...):
    agent_id, agent_name, role = _get_current_agent_info(state)
    
    yield encoder.encode(EventBuilder.tool_input_start(tool_call_id, tool_name))
    yield encoder.encode(
        EventBuilder.agent_tool_input_start(agent_id, agent_name, role, tool_call_id, tool_name)
    )

    yield encoder.encode(EventBuilder.tool_input_available(tool_call_id, tool_name, args))
    yield encoder.encode(
        EventBuilder.agent_tool_input_available(agent_id, agent_name, role, tool_call_id, tool_name, args)
    )
```

Update `_emit_tool_complete()`:
```python
async def _emit_tool_complete(...):
    agent_id, agent_name, role = _get_current_agent_info(state)
    
    yield encoder.encode(EventBuilder.tool_output_available(tool_call_id, tool_result))
    yield encoder.encode(
        EventBuilder.agent_tool_output_available(agent_id, agent_name, role, tool_call_id, tool_result)
    )
```

Update `_finalize_stream()` for end events:
```python
async def _finalize_stream(...):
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
    # ... rest
```

## Expected Event Flow

```
start
data-agent-start                    → {agentId: "research-team", role: "leader"}
start-step
reasoning-start                     → {id: "r1"}
data-agent-reasoning-start          → {agentId: "research-team", role: "leader", id: "r1"}
reasoning-delta                     → {id: "r1", delta: "Analyzing..."}
data-agent-reasoning-delta          → {agentId: "research-team", role: "leader", id: "r1", delta: "Analyzing..."}
reasoning-end                       → {id: "r1"}
data-agent-reasoning-end            → {agentId: "research-team", role: "leader", id: "r1"}
tool-input-start                    → {toolCallId: "c1", toolName: "delegate_task_to_member"}
data-agent-tool-input-start         → {agentId: "research-team", role: "leader", toolCallId: "c1", toolName: "delegate_task_to_member"}
tool-input-available                → {toolCallId: "c1", input: {...}}
data-agent-tool-input-available     → {agentId: "research-team", role: "leader", toolCallId: "c1", input: {...}}
data-delegation-start               → {toAgents: ["researcher"]}
data-agent-start                    → {agentId: "researcher", role: "member"}
reasoning-start                     → {id: "r2"}
data-agent-reasoning-start          → {agentId: "researcher", role: "member", id: "r2"}
...
text-start                          → {id: "t1"}
data-agent-text-start               → {agentId: "researcher", role: "member", id: "t1"}
text-delta                          → {id: "t1", delta: "Found projects..."}
data-agent-text-delta               → {agentId: "researcher", role: "member", id: "t1", delta: "Found projects..."}
text-end                            → {id: "t1"}
data-agent-text-end                 → {agentId: "researcher", role: "member", id: "t1"}
data-agent-complete                 → {agentId: "researcher", usage: {...}}
tool-output-available               → {toolCallId: "c1", output: "..."}
data-agent-tool-output-available    → {agentId: "research-team", role: "leader", toolCallId: "c1", output: "..."}
data-delegation-complete            → {...}
text-start                          → {id: "t2"}
data-agent-text-start               → {agentId: "research-team", role: "leader", id: "t2"}
...
data-agent-complete                 → {agentId: "research-team", usage: {...}}
finish-step
finish
```

## Frontend Usage

```typescript
const { messages, data } = useChat({
  onDataMessage: (message) => {
    switch (message.type) {
      case 'data-agent-reasoning-delta':
        showAgentThinking(message.data.agentId, message.data.delta);
        break;
      case 'data-agent-text-delta':
        appendToAgentOutput(message.data.agentId, message.data.delta);
        break;
      case 'data-agent-tool-input-available':
        showAgentToolCall(message.data.agentId, message.data.toolName, message.data.input);
        break;
    }
  }
});
```

## Backward Compatibility

- Standard events still emitted for SDK compatibility
- `data-agent-*` events are additive
- Frontends that don't use them can ignore
