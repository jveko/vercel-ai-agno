"""
Vercel AI SDK Interface for Agno.

Implements Vercel AI SDK UI Message Stream Protocol v1.
Reference: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol

Protocol Version Support:
- Stream Protocol: v1 (message-start, text-delta, tool-input-available, etc.)
- Message Format: v6 parts-based (recommended) and legacy v5 (backwards compatible)

Example usage with AgentOS:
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

Standalone usage:
    ```python
    from fastapi import FastAPI
    from agno.agent import Agent
    from vercel_ai import VercelAI

    app = FastAPI()
    agent = Agent(model=OpenAIChat(id="gpt-4o"))

    vercel_ai = VercelAI(agent=agent, prefix="/api")
    app.include_router(vercel_ai.get_router())
    # Creates endpoints at POST /api/chat and GET /api/status
    ```

Supported stream events:
- Message lifecycle: start, finish
- Text streaming: text-start, text-delta, text-end
- Reasoning streaming: reasoning-start, reasoning-delta, reasoning-end
- Tool calls: tool-input-start, tool-input-available, tool-output-available
- Step tracking: start-step, finish-step
- Sources: source-url, source-document
- Files: file
- Custom data: data-*
- Errors: error

Team orchestration events (custom data events):
- Agent lifecycle: data-agent-start, data-agent-complete
- Delegation: data-delegation-start, data-delegation-complete
- Agent-attributed content: data-agent-text-*, data-agent-reasoning-*, data-agent-tool-*
"""

from .adapter import VercelAIAdapter
from .encoder import SSEEncoder
from .events import EventBuilder, convert_agno_metrics_to_ai_sdk_usage
from .interface import VercelAI
from .router import (
    ChatRequest,
    HTTPClientManager,
    SessionMessagesResponse,
    StatusResponse,
    attach_routes,
    attach_session_routes,
    get_session_messages,
)
from .state import AgentStackEntry, StreamState
from .types import (
    DELEGATION_TOOL_NAMES,
    AgentContext,
    AgentRole,
    DataEventType,
    DelegationInfo,
    DelegationToolName,
    EventType,
    FilePart,
    FinishReason,
    PartState,
    ReasoningPart,
    SourceUrlPart,
    StepStartPart,
    StreamHeaders,
    TextPart,
    ToolInvocation,
    ToolPart,
    ToolState,
    UIMessage,
    VercelMessage,
)
from .utils import (
    StreamProcessingError,
    convert_agno_runs_to_vercel_messages,
    convert_messages,
    map_agno_stream,
)

__version__ = "0.1.0"

__all__ = [
    # Version
    "__version__",
    # Main interface (for AgentOS)
    "VercelAI",
    # Adapter (for standalone use)
    "VercelAIAdapter",
    # Router utilities
    "attach_routes",
    "attach_session_routes",
    "get_session_messages",
    "ChatRequest",
    "StatusResponse",
    "SessionMessagesResponse",
    "HTTPClientManager",
    # Core event types
    "EventType",
    "FinishReason",
    "StreamHeaders",
    # Legacy v5 types (backwards compatibility)
    "ToolInvocation",
    "VercelMessage",
    # v6 parts-based types (recommended)
    "UIMessage",
    "TextPart",
    "ReasoningPart",
    "StepStartPart",
    "ToolPart",
    "ToolState",
    "PartState",
    "FilePart",
    "SourceUrlPart",
    # Team orchestration types
    "AgentContext",
    "AgentRole",
    "DelegationInfo",
    "DataEventType",
    "AgentStackEntry",
    # Delegation tool configuration
    "DelegationToolName",
    "DELEGATION_TOOL_NAMES",
    # Low-level utilities
    "SSEEncoder",
    "EventBuilder",
    "StreamState",
    "convert_messages",
    "convert_agno_runs_to_vercel_messages",
    "convert_agno_metrics_to_ai_sdk_usage",
    "map_agno_stream",
    # Exceptions
    "StreamProcessingError",
]
