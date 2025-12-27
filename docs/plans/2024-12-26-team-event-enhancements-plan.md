# Team Event Enhancements Plan

## Overview

Enhance the Vercel AI SDK adapter's team event handling with model attribution and per-agent usage tracking, inspired by Mastra SDK's network patterns.

## Current State

The adapter emits these custom data events for team orchestration:
- `data-agent-start`: Agent identity when starting
- `data-agent-complete`: Agent identity when finishing
- `data-delegation-start`: Delegation tool invocation
- `data-delegation-complete`: Delegation completion

### Current `data-agent-start` Payload
```json
{
  "type": "data-agent-start",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "runId": "run_abc123",
    "parentRunId": "run_leader",
    "teamId": null,
    "teamName": null
  }
}
```

### Current `data-agent-complete` Payload
```json
{
  "type": "data-agent-complete",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "runId": "run_abc123"
  }
}
```

## Proposed Enhancements

### Enhancement 1: Model Info in Agent Start

Add `model` and `modelProvider` to `data-agent-start` events.

**Value:** Shows which LLM model each agent uses (e.g., GPT-4 for leader, GPT-3.5 for members).

**Source:** `RunStartedEvent` has `model` and `model_provider` fields.

**New Payload:**
```json
{
  "type": "data-agent-start",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "runId": "run_abc123",
    "parentRunId": "run_leader",
    "teamId": null,
    "teamName": null,
    "model": "gpt-4o-mini",
    "modelProvider": "openai"
  }
}
```

### Enhancement 2: Usage Metrics in Agent Complete

Add token usage to `data-agent-complete` events.

**Value:** Per-agent cost tracking and visibility into token consumption.

**Source:** `RunCompletedEvent` has `metrics` field with token counts.

**New Payload:**
```json
{
  "type": "data-agent-complete",
  "data": {
    "agentId": "researcher",
    "agentName": "Researcher",
    "role": "member",
    "runId": "run_abc123",
    "usage": {
      "inputTokens": 150,
      "outputTokens": 250,
      "totalTokens": 400
    }
  }
}
```

## Implementation Details

### File Changes

| File | Changes |
|------|---------|
| `types.py` | Add `model`, `model_provider` to `AgentContext` |
| `state.py` | Add `model`, `model_provider`, `metrics` to `AgentStackEntry` |
| `events.py` | Update `agent_start()` and `agent_complete()` to include new fields |
| `utils.py` | Extract model info from `RunStartedEvent`, metrics from completion |

### 1. types.py - Update AgentContext

```python
@dataclass
class AgentContext:
    """Agent identity for attribution events."""

    agent_id: str
    agent_name: str
    role: str  # "leader" | "member"
    run_id: str | None = None
    parent_run_id: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    # New fields
    model: str | None = None
    model_provider: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result = {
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
```

### 2. state.py - Update AgentStackEntry

```python
@dataclass
class AgentStackEntry:
    """Tracks an active agent in the execution stack."""

    agent_id: str
    agent_name: str
    role: str  # "leader" | "member"
    run_id: str | None = None
    parent_run_id: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    # New fields
    model: str | None = None
    model_provider: str | None = None
    metrics: dict | None = None  # Captured on completion
```

### 3. events.py - Update Event Builders

```python
@staticmethod
def agent_complete(ctx: AgentContext, usage: dict | None = None) -> dict[str, Any]:
    """Emit agent-complete event when an agent finishes working."""
    data = {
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
```

### 4. utils.py - Extract Model and Metrics

Update `_get_agent_context_from_event()`:
```python
def _get_agent_context_from_event(event: Any) -> AgentContext | None:
    # ... existing code ...
    
    # Extract model info from RunStartedEvent
    model = getattr(event, "model", None)
    model_provider = getattr(event, "model_provider", None)

    return AgentContext(
        # ... existing fields ...
        model=model or None,
        model_provider=model_provider or None,
    )
```

Update `_handle_agent_start()`:
```python
async def _handle_agent_start(
    event: Any, state: StreamState, encoder: SSEEncoder
) -> AsyncGenerator[bytes, None]:
    ctx = _get_agent_context_from_event(event)
    if not ctx:
        return

    # ... existing duplicate check ...

    entry = AgentStackEntry(
        # ... existing fields ...
        model=ctx.model,
        model_provider=ctx.model_provider,
    )
    state.push_agent(entry)

    yield encoder.encode(EventBuilder.agent_start(ctx))
```

Update `_handle_agent_complete()` to accept metrics:
```python
async def _handle_agent_complete(
    state: StreamState, encoder: SSEEncoder, metrics: dict | None = None
) -> AsyncGenerator[bytes, None]:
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
        # Convert metrics to AI SDK usage format
        usage = None
        if metrics:
            usage = convert_agno_metrics_to_ai_sdk_usage(metrics)
        yield encoder.encode(EventBuilder.agent_complete(ctx, usage))
```

Update `map_agno_stream()` completion handling:
```python
# In the completion event handling section
if _is_complete(event, event_type, TeamRunEvent):
    metrics = _extract_metrics(event)
    async for chunk in _handle_agent_complete(state, encoder, metrics):
        yield chunk
```

## Event Flow Example

```
start
data-agent-start     → {agentName: "Research Team", role: "leader", model: "gpt-4o", modelProvider: "openai"}
start-step
text-delta           → leader content
data-delegation-start → {toAgents: ["Researcher"]}
data-agent-start     → {agentName: "Researcher", role: "member", model: "gpt-4o-mini", modelProvider: "openai"}
text-delta           → member content
data-agent-complete  → {agentName: "Researcher", usage: {inputTokens: 150, outputTokens: 250}}
data-delegation-complete
text-delta           → leader synthesis
data-agent-complete  → {agentName: "Research Team", usage: {inputTokens: 500, outputTokens: 800}}
finish-step
finish
```

## Testing

1. Run existing team example to verify events still work
2. Check that model info appears in agent-start events
3. Verify usage metrics appear in agent-complete events
4. Confirm backward compatibility (frontend should handle optional fields)

## Not Implementing (YAGNI)

- `selectionReason`: Not available in Agno events
- `iteration`: Not available in Agno events  
- `data-team-status` cumulative snapshot: Too complex for current needs
