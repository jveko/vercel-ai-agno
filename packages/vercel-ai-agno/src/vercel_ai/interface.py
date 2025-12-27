"""
VercelAI Interface for Agno.

Exposes Agno agents via the Vercel AI SDK UI Message Stream Protocol.
Reference: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, cast

from agno.os.interfaces.base import BaseInterface
from fastapi.routing import APIRouter

from .router import attach_routes, attach_session_routes

if TYPE_CHECKING:
    from agno.agent import Agent
    from agno.agent.remote import RemoteAgent
    from agno.team import Team
    from agno.team.remote import RemoteTeam


class VercelAI(BaseInterface):
    """
    Vercel AI SDK interface for Agno agents and teams.

    Exposes an Agno Agent or Team via the Vercel AI SDK UI Message Stream Protocol,
    compatible with useChat() and other Vercel AI SDK frontend hooks.

    Endpoints created:
    - POST /chat - Stream chat completions
    - GET /status - Health check
    - GET /chat/{session_id} - Get session history

    Example with AgentOS:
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

    Example standalone:
        ```python
        from fastapi import FastAPI
        from agno.agent import Agent
        from vercel_ai import VercelAI

        app = FastAPI()
        agent = Agent(model=OpenAIChat(id="gpt-4o"))

        vercel_ai = VercelAI(agent=agent, prefix="/api")
        app.include_router(vercel_ai.get_router())
        ```
    """

    type: str = "vercelai"
    version: str = "1.0"

    def __init__(
        self,
        agent: Agent | RemoteAgent | None = None,
        team: Team | RemoteTeam | None = None,
        prefix: str = "",
        tags: list[str | Enum] | None = None,
        agno_api_url: str = "http://localhost:8000",
    ) -> None:
        """
        Initialize the VercelAI interface.

        Args:
            agent: The agent to expose via Vercel AI SDK.
                Either agent or team must be provided.
            team: The team to expose via Vercel AI SDK.
                Either agent or team must be provided.
            prefix: URL prefix for all routes (e.g., "/api" creates /api/chat).
            tags: OpenAPI tags for the routes. Defaults to ["VercelAI"].
            agno_api_url: Base URL for Agno API, used by the session
                history endpoint. Defaults to "http://localhost:8000".

        Raises:
            ValueError: If neither agent nor team is provided.
        """
        if not (agent or team):
            raise ValueError("VercelAI requires an agent or a team")

        self.agent = agent
        self.team = team
        self.prefix = prefix
        self.tags = cast(list[str], tags if tags is not None else ["VercelAI"])
        self.agno_api_url = agno_api_url
        self.router: APIRouter | None = None

    def get_router(self, use_async: bool = True, **kwargs) -> APIRouter:
        """
        Build and return the FastAPI router with Vercel AI SDK endpoints.

        Creates the following endpoints:
        - POST {prefix}/chat - Stream chat completions
        - GET {prefix}/status - Health check
        - GET {prefix}/chat/{session_id} - Get session history

        Args:
            use_async: Whether to use async handlers (always True for this interface).

        Returns:
            Configured APIRouter ready to be included in a FastAPI app.
        """
        self.router = APIRouter(
            prefix=self.prefix, tags=cast(list[str | Enum] | None, self.tags)
        )

        self.router = attach_routes(
            router=self.router,
            agent=self.agent,
            team=self.team,
        )

        self.router = attach_session_routes(
            router=self.router,
            agno_api_url=self.agno_api_url,
        )

        return self.router
