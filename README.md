# agno-vercel

Vercel AI SDK adapter for [Agno](https://github.com/agno-agi/agno) agents and teams.

This package enables streaming Agno agents and teams to frontend applications using the [Vercel AI SDK](https://sdk.vercel.ai/) protocol, compatible with `useChat()` and other Vercel AI SDK hooks.

## Features

- Vercel AI SDK UI Message Stream Protocol v1 implementation
- Support for both Agno `Agent` and `Team`
- Text streaming with `text-delta` events
- Reasoning/thinking token streaming
- Tool call execution with progress events
- Step tracking for multi-turn conversations
- Session history management
- FastAPI integration via `AgentOS` or standalone router

## Installation

```bash
# Using uv (recommended)
uv add vercel-ai-agno

# Using pip
pip install vercel-ai-agno
```

## Quick Start

### With AgentOS

```python
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from agno.os import AgentOS
from vercel_ai import VercelAI

agent = Agent(
    name="My Agent",
    model=OpenAIChat(id="gpt-4o"),
)

agent_os = AgentOS(
    agents=[agent],
    interfaces=[VercelAI(agent=agent)]
)

app = agent_os.get_app()

if __name__ == "__main__":
    agent_os.serve(app="main:app", reload=True)
```

### Standalone with FastAPI

```python
from fastapi import FastAPI
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from vercel_ai import VercelAI

app = FastAPI()
agent = Agent(model=OpenAIChat(id="gpt-4o"))

vercel_ai = VercelAI(agent=agent, prefix="/api")
app.include_router(vercel_ai.get_router())
# Creates endpoints at POST /api/chat and GET /api/status
```

### With Teams

```python
from agno.agent import Agent
from agno.team import Team
from agno.os import AgentOS
from vercel_ai import VercelAI

researcher = Agent(
    name="Researcher",
    role="Research and gather information",
    model=model,
)

writer = Agent(
    name="Writer",
    role="Write and synthesize content",
    model=model,
)

team = Team(
    name="Research Team",
    model=model,
    members=[researcher, writer],
)

agent_os = AgentOS(
    teams=[team],
    interfaces=[VercelAI(team=team, prefix="/team")]
)
```

## Frontend Integration

Use with Vercel AI SDK's `useChat` hook:

```typescript
import { useChat } from "ai/react";

export function Chat() {
  const { messages, input, handleInputChange, handleSubmit } = useChat({
    api: "/api/chat",
  });

  return (
    <div>
      {messages.map((m) => (
        <div key={m.id}>
          {m.role}: {m.content}
        </div>
      ))}
      <form onSubmit={handleSubmit}>
        <input value={input} onChange={handleInputChange} />
        <button type="submit">Send</button>
      </form>
    </div>
  );
}
```

## API Endpoints

The adapter creates the following endpoints:

| Method | Path | Description |
|--------|------|-------------|
| POST | `/chat` | Stream chat completions |
| GET | `/status` | Health check endpoint |
| GET | `/chat/{session_id}` | Get session history |

## Supported Stream Events

- Message lifecycle: `message-start`, `message-finish`
- Text streaming: `text-start`, `text-delta`, `text-end`
- Reasoning: `reasoning-start`, `reasoning-delta`, `reasoning-end`
- Tool calls: `tool-input-start`, `tool-input-available`, `tool-output-available`
- Steps: `start-step`, `finish-step`
- Sources: `source-url`, `source-document`
- Files: `file`
- Errors: `error`

## Development

```bash
# Install dependencies
uv sync

# Run development server
make dev

# Run linting
make lint

# Run type checking
make typecheck

# Run all checks
make check
```

## Project Structure

```
agno-vercel/
├── packages/
│   └── vercel-ai-agno/     # The main adapter package
│       └── src/vercel_ai/
│           ├── adapter.py   # Core streaming adapter
│           ├── encoder.py   # SSE encoder
│           ├── events.py    # Event builder
│           ├── interface.py # AgentOS interface
│           ├── router.py    # FastAPI routes
│           ├── state.py     # Stream state management
│           ├── types.py     # Type definitions
│           └── utils.py     # Utility functions
├── examples/
│   └── demo/               # Demo application
├── pyproject.toml
└── Makefile
```

## Requirements

- Python >= 3.12
- agno >= 2.3.21
- FastAPI >= 0.100.0

## License

MIT
