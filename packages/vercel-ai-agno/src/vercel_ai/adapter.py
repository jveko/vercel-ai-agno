"""
Vercel AI SDK Adapter for Agno.

Converts Agno Agent/Team streams to Vercel AI SDK UI Message Stream Protocol v1.
Reference: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from .encoder import SSEEncoder
from .events import EventBuilder
from .state import StreamState
from .types import StreamHeaders
from .utils import convert_messages, map_agno_stream

if TYPE_CHECKING:
    from agno.agent import Agent
    from agno.agent.remote import RemoteAgent
    from agno.team import Team
    from agno.team.remote import RemoteTeam

    AgentType = Agent | RemoteAgent
    TeamType = Team | RemoteTeam
    ExecutorType = AgentType | TeamType

logger = logging.getLogger(__name__)

HEADERS = StreamHeaders()


async def run_agent(
    agent: AgentType,
    messages: list[Any],
    state: StreamState,
    encoder: SSEEncoder,
    session_id: str | None = None,
    user_id: str | None = None,
    **kwargs: Any,
) -> AsyncIterator[bytes]:
    """Run an Agent, streaming response in Vercel AI SDK format."""
    agno_stream = agent.arun(
        input=messages,
        session_id=session_id,
        user_id=user_id,
        stream=True,
        stream_events=True,
        **kwargs,
    )

    async for chunk in map_agno_stream(agno_stream, state, encoder):
        yield chunk


async def run_team(
    team: TeamType,
    messages: list[Any],
    state: StreamState,
    encoder: SSEEncoder,
    session_id: str | None = None,
    user_id: str | None = None,
    **kwargs: Any,
) -> AsyncIterator[bytes]:
    """Run a Team, streaming response in Vercel AI SDK format."""
    agno_stream = team.arun(
        input=messages,
        session_id=session_id,
        user_id=user_id,
        stream=True,
        stream_events=True,
        **kwargs,
    )

    async for chunk in map_agno_stream(agno_stream, state, encoder):
        yield chunk


class VercelAIAdapter:
    """
    Adapter for streaming Agno Agent/Team responses in Vercel AI SDK format.

    Example:
        ```python
        from fastapi import FastAPI
        from fastapi.responses import StreamingResponse
        from agno import Agent
        from vercel_ai import VercelAIAdapter

        agent = Agent(name="Assistant", model="gpt-4")
        adapter = VercelAIAdapter(agent=agent)

        @app.post("/api/chat")
        async def chat(request: ChatRequest):
            return StreamingResponse(
                adapter.stream_response(request.messages),
                media_type="text/event-stream",
                headers=adapter.get_response_headers(),
            )
        ```
    """

    __slots__ = ("agent", "team", "name")

    def __init__(
        self,
        agent: AgentType | None = None,
        team: TeamType | None = None,
    ) -> None:
        from agno.agent import Agent
        from agno.agent.remote import RemoteAgent
        from agno.team import Team
        from agno.team.remote import RemoteTeam

        if agent is None and team is None:
            raise ValueError("Either agent or team must be provided")

        if agent is not None and not isinstance(agent, (Agent, RemoteAgent)):
            raise TypeError(
                f"Expected Agent or RemoteAgent, got {type(agent).__name__}"
            )

        if team is not None and not isinstance(team, (Team, RemoteTeam)):
            raise TypeError(f"Expected Team or RemoteTeam, got {type(team).__name__}")

        self.agent = agent
        self.team = team
        executor = agent if agent is not None else team
        assert executor is not None  # Already validated above
        self.name = executor.name

    def get_response_headers(self) -> dict[str, str]:
        """Get required HTTP headers for Vercel AI SDK compatibility."""
        return {
            HEADERS.STREAM_HEADER: HEADERS.STREAM_HEADER_VALUE,
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }

    async def stream_response(
        self,
        messages: list[dict[str, Any]],
        session_id: str | None = None,
        user_id: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[bytes]:
        """
        Stream responses from Agno in Vercel AI SDK format.

        Args:
            messages: Message history from Vercel AI SDK
            session_id: Optional session ID for context
            user_id: Optional user ID
            **kwargs: Additional arguments for agent/team run

        Yields:
            SSE-formatted bytes compatible with Vercel AI SDK
        """
        state = StreamState()
        encoder = SSEEncoder()
        agno_messages = convert_messages(messages)

        if not agno_messages:
            state.reset()
            yield encoder.encode(EventBuilder.start(state.message_id))
            yield encoder.encode(EventBuilder.finish())
            yield encoder.done()
            return

        if self.agent is not None:
            stream = run_agent(
                self.agent,
                agno_messages,
                state,
                encoder,
                session_id=session_id,
                user_id=user_id,
                **kwargs,
            )
        elif self.team is not None:
            stream = run_team(
                self.team,
                agno_messages,
                state,
                encoder,
                session_id=session_id,
                user_id=user_id,
                **kwargs,
            )
        else:
            # Should never happen due to __init__ validation
            raise RuntimeError("No agent or team configured")

        async for chunk in stream:
            yield chunk

    def emit_source_url(
        self, source_id: str, url: str, title: str | None = None
    ) -> bytes:
        """Emit a source URL event."""
        return SSEEncoder.encode(EventBuilder.source_url(source_id, url, title))

    def emit_source_document(
        self,
        source_id: str,
        media_type: str,
        title: str | None = None,
        content: str | None = None,
    ) -> bytes:
        """Emit a source document event."""
        return SSEEncoder.encode(
            EventBuilder.source_document(source_id, media_type, title, content)
        )

    def emit_file(
        self, url: str, media_type: str, filename: str | None = None
    ) -> bytes:
        """Emit a file event."""
        return SSEEncoder.encode(EventBuilder.file(url, media_type, filename))

    def emit_data(
        self,
        data_type: str,
        data: dict[str, Any],
        data_id: str | None = None,
        transient: bool = False,
    ) -> bytes:
        """Emit a custom data event."""
        return SSEEncoder.encode(EventBuilder.data(data_type, data, data_id, transient))
