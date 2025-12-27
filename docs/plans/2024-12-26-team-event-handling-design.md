# Team Event Handling Design

## Overview

Add custom data events to the Vercel AI SDK adapter to surface agent identity and delegation visibility when streaming team responses.

## Goals

1. **Attribution visibility** - Show which agent (Researcher, Writer, Leader) is currently working/streaming
2. **Delegation tracking** - Surface when the team leader delegates to members
3. **Parallel execution awareness** - Show when multiple members run in parallel
4. **Member response separation** - Display each member's response as distinct UI blocks

## Approach

Use custom `data-*` events alongside standard Vercel AI SDK events. Frontend uses `onDataMessage` callback to track agent state.

## Event Types

### Agent Lifecycle Events

```typescript
// data-agent-start
{
  type: "data-agent-start",
  data: {
    agentId: string,
    agentName: string,
    role: "leader" | "member",
    runId: string | null,
    parentRunId: string | null,
    teamId: string | null,
    teamName: string | null
  }
}

// data-agent-complete
{
  type: "data-agent-complete",
  data: {
    agentId: string,
    agentName: string,
    role: "leader" | "member",
    runId: string | null
  }
}
```

### Delegation Events

```typescript
// data-delegation-start
{
  type: "data-delegation-start",
  data: {
    fromAgentId: string,
    fromAgentName: string,
    toAgents: Array<{agentId: string, agentName: string}>,
    taskDescription: string | null,
    runId: string | null
  }
}

// data-delegation-complete
{
  type: "data-delegation-complete",
  data: {
    fromAgentId: string,
    fromAgentName: string,
    toAgents: Array<{agentId: string, agentName: string}>,
    runId: string | null
  }
}
```

## Event Flow Example

```
start
data-agent-start     → {agentName: "Research Team", role: "leader"}
start-step
text-delta           → leader content
data-delegation-start → {toAgents: ["Researcher", "Writer"]}
data-agent-start     → {agentName: "Researcher", role: "member"}
text-delta           → member content  
data-agent-complete  → {agentName: "Researcher"}
data-agent-start     → {agentName: "Writer", role: "member"}
text-delta           → member content
data-agent-complete  → {agentName: "Writer"}
data-delegation-complete
text-delta           → leader synthesis
data-agent-complete  → {agentName: "Research Team"}
finish-step
finish
```

## Implementation

### File Changes

| File | Changes |
|------|---------|
| `types.py` | Add `DataEventType`, `AgentContext`, `DelegationInfo` dataclasses |
| `events.py` | Add `agent_start()`, `agent_complete()`, `delegation_start()`, `delegation_complete()` methods |
| `state.py` | Add `AgentStackEntry`, `agent_stack`, `current_agent`, `pending_delegation`, stack methods |
| `utils.py` | Add helper functions and update `map_agno_stream()` |

### Types (types.py)

```python
class DataEventType(str, Enum):
    """Custom data event types for team orchestration."""
    AGENT_START = "agent-start"
    AGENT_COMPLETE = "agent-complete"
    DELEGATION_START = "delegation-start"
    DELEGATION_COMPLETE = "delegation-complete"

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

@dataclass  
class DelegationInfo:
    """Delegation event payload."""
    from_agent_id: str
    from_agent_name: str
    to_agents: list[dict]  # [{agent_id, agent_name}]
    task_description: str | None = None
    run_id: str | None = None
```

### State Tracking (state.py)

```python
@dataclass
class AgentStackEntry:
    """Tracks an active agent in the execution stack."""
    agent_id: str
    agent_name: str
    role: str
    run_id: str | None = None
    parent_run_id: str | None = None
    team_id: str | None = None
    team_name: str | None = None

class StreamState:
    # New fields
    agent_stack: list[AgentStackEntry]
    current_agent: AgentStackEntry | None
    pending_delegation: DelegationInfo | None
    
    def push_agent(self, entry: AgentStackEntry) -> None:
        self.agent_stack.append(entry)
        self.current_agent = entry
    
    def pop_agent(self) -> AgentStackEntry | None:
        if self.agent_stack:
            popped = self.agent_stack.pop()
            self.current_agent = self.agent_stack[-1] if self.agent_stack else None
            return popped
        return None
```

### Event Builders (events.py)

```python
@staticmethod
def agent_start(ctx: AgentContext) -> dict[str, Any]:
    return {
        "type": "data-agent-start",
        "data": {
            "agentId": ctx.agent_id,
            "agentName": ctx.agent_name,
            "role": ctx.role,
            "runId": ctx.run_id,
            "parentRunId": ctx.parent_run_id,
            "teamId": ctx.team_id,
            "teamName": ctx.team_name,
        },
    }

@staticmethod
def agent_complete(ctx: AgentContext) -> dict[str, Any]:
    return {
        "type": "data-agent-complete",
        "data": {
            "agentId": ctx.agent_id,
            "agentName": ctx.agent_name,
            "role": ctx.role,
            "runId": ctx.run_id,
        },
    }

@staticmethod
def delegation_start(info: DelegationInfo) -> dict[str, Any]:
    return {
        "type": "data-delegation-start",
        "data": {
            "fromAgentId": info.from_agent_id,
            "fromAgentName": info.from_agent_name,
            "toAgents": info.to_agents,
            "taskDescription": info.task_description,
            "runId": info.run_id,
        },
    }

@staticmethod
def delegation_complete(info: DelegationInfo) -> dict[str, Any]:
    return {
        "type": "data-delegation-complete",
        "data": {
            "fromAgentId": info.from_agent_id,
            "fromAgentName": info.from_agent_name,
            "toAgents": info.to_agents,
            "runId": info.run_id,
        },
    }
```

### Stream Mapping (utils.py)

Key detection logic:
- Agent transitions: Check `agent_id`/`team_id` on `RunStartedEvent`
- Delegation: Check if `tool_name` is `delegate_task_to_members`
- Role: Determine from `parent_run_id` (present = member, absent = leader)

## Frontend Usage

```typescript
const { messages, data } = useChat({
  onDataMessage: (message) => {
    if (message.type === 'data-agent-start') {
      // Update UI to show which agent is working
      setCurrentAgent(message.data);
    }
    if (message.type === 'data-delegation-start') {
      // Show delegation in progress
      setDelegation(message.data);
    }
  }
});
```

## Notes

- Text attribution uses agent-start/complete boundaries (not per-delta)
- Parallel member execution streams interleaved events
- Stack-based tracking handles nested: Leader → Member → Leader
