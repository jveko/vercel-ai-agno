# vercel-ai-agno

Vercel AI SDK adapter for [Agno](https://github.com/agno-agi/agno) agents and teams.

Implements [Vercel AI SDK UI Message Stream Protocol v1](https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol) for seamless integration with `useChat()` and other Vercel AI SDK frontend hooks.

## Installation

```bash
pip install vercel-ai-agno
```

## Usage

### With AgentOS

```python
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from agno.os import AgentOS
from vercel_ai import VercelAI

agent = Agent(model=OpenAIChat(id="gpt-4o"))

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

### Low-level Adapter

```python
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from agno.agent import Agent
from vercel_ai import VercelAIAdapter

agent = Agent(name="Assistant", model="gpt-4")
adapter = VercelAIAdapter(agent)

@app.post("/api/chat")
async def chat(request: ChatRequest):
    return StreamingResponse(
        adapter.stream_response(request.messages),
        media_type="text/event-stream",
        headers=adapter.get_response_headers(),
    )
```

## Features

- Message lifecycle (start, finish)
- Text streaming (text-start, text-delta, text-end)
- Reasoning streaming (reasoning-start, reasoning-delta, reasoning-end)
- Tool calls (tool-input-start, tool-input-available, tool-output-available)
- Step tracking (start-step, finish-step)
- Sources (source-url, source-document)
- Files (file)
- Custom data (data-*)
- Errors (error)

## License

MIT
