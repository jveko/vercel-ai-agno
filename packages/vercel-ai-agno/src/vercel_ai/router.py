"""
FastAPI router for Vercel AI SDK interface.

Provides attach_routes() to add Vercel AI SDK endpoints to a FastAPI router.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from .adapter import HEADERS, run_agent, run_team
from .encoder import SSEEncoder
from .state import StreamState
from .utils import convert_agno_runs_to_vercel_messages, convert_messages

if TYPE_CHECKING:
    from agno.agent import Agent
    from agno.agent.remote import RemoteAgent
    from agno.team import Team
    from agno.team.remote import RemoteTeam

# Validation constants
MAX_MESSAGES = 500
MAX_MESSAGE_CONTENT_LENGTH = 100_000
SESSION_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,128}$")
USER_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_@.-]{1,128}$")


class ChatRequest(BaseModel):
    """Standard chat request format for Vercel AI SDK."""

    messages: list[dict[str, Any]] = Field(
        ...,
        min_length=1,
        max_length=MAX_MESSAGES,
        description="Message history from the client",
    )
    session_id: str | None = Field(
        default=None,
        max_length=128,
        description="Optional session ID for context persistence",
    )
    user_id: str | None = Field(
        default=None,
        max_length=128,
        description="Optional user ID for tracking",
    )
    agent_id: str | None = Field(
        default=None,
        max_length=128,
        description="Agent ID for multi-agent routing",
    )
    team_id: str | None = Field(
        default=None,
        max_length=128,
        description="Team ID for multi-team routing",
    )

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, v: str | None) -> str | None:
        if v is not None and not SESSION_ID_PATTERN.match(v):
            msg = "session_id must be 1-128 alphanumeric chars, hyphens, or underscores"
            raise ValueError(msg)
        return v

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, v: str | None) -> str | None:
        if v is not None and not USER_ID_PATTERN.match(v):
            msg = "user_id must be 1-128 alphanumeric chars, @, ., -, or _"
            raise ValueError(msg)
        return v

    @field_validator("messages")
    @classmethod
    def validate_messages(cls, v: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for i, msg in enumerate(v):
            content = msg.get("content", "")
            if isinstance(content, str) and len(content) > MAX_MESSAGE_CONTENT_LENGTH:
                raise ValueError(f"Message {i} exceeds max length")
        return v


class StatusResponse(BaseModel):
    """Status response for health checks."""

    status: str = "ok"
    interface: str = "vercelai"
    version: str = "1.0"


class SessionMessagesResponse(BaseModel):
    """Response containing Vercel AI SDK formatted messages."""

    session_id: str
    messages: list[dict[str, Any]]


class HTTPClientManager:
    """
    Manages shared HTTP client lifecycle for connection pooling.

    Thread-safe singleton pattern using asyncio.Lock to prevent
    race conditions when multiple coroutines request a client simultaneously.
    """

    _client: httpx.AsyncClient | None = None
    _timeout: httpx.Timeout = httpx.Timeout(30.0)
    _lock: asyncio.Lock | None = None

    @classmethod
    def _get_lock(cls) -> asyncio.Lock:
        """Get or create the lock (must be created in async context)."""
        if cls._lock is None:
            cls._lock = asyncio.Lock()
        return cls._lock

    @classmethod
    async def get_client(cls) -> httpx.AsyncClient:
        """Get or create the shared HTTP client (thread-safe)."""
        async with cls._get_lock():
            if cls._client is None or cls._client.is_closed:
                cls._client = httpx.AsyncClient(timeout=cls._timeout)
        return cls._client

    @classmethod
    async def close(cls) -> None:
        """Close the shared HTTP client."""
        async with cls._get_lock():
            if cls._client is not None and not cls._client.is_closed:
                await cls._client.aclose()
                cls._client = None

    @classmethod
    @asynccontextmanager
    async def lifespan(cls) -> AsyncGenerator[None, None]:
        """Context manager for FastAPI lifespan events."""
        yield
        await cls.close()


def attach_routes(
    router: APIRouter,
    agent: Agent | RemoteAgent | None = None,
    team: Team | RemoteTeam | None = None,
    agents: dict[str, Agent | RemoteAgent] | None = None,
    teams: dict[str, Team | RemoteTeam] | None = None,
    path: str = "/chat",
) -> APIRouter:
    """
    Attach Vercel AI SDK routes to a FastAPI router.

    Args:
        router: FastAPI APIRouter instance
        agent: Single Agno Agent to expose (used when agent_id not in request)
        team: Single Agno Team to expose (used when team_id not in request)
        agents: Registry of agents by ID for dynamic lookup
        teams: Registry of teams by ID for dynamic lookup
        path: Chat endpoint path (default: "/chat")

    Returns:
        The router with attached routes

    Raises:
        ValueError: If no agent, team, agents, or teams provided
    """
    if agent is None and team is None and not agents and not teams:
        raise ValueError("Either agent, team, agents, or teams must be provided")

    @router.post(path)
    async def chat(request: ChatRequest) -> StreamingResponse:
        """Stream chat responses in Vercel AI SDK format."""
        state = StreamState()
        encoder = SSEEncoder()
        agno_messages = convert_messages(request.messages)

        # Resolve agent or team from request or defaults
        resolved_agent = None
        resolved_team = None

        if request.agent_id and agents:
            resolved_agent = agents.get(request.agent_id)
            if not resolved_agent:
                raise HTTPException(
                    status_code=404, detail=f"Agent '{request.agent_id}' not found"
                )
        elif request.team_id and teams:
            resolved_team = teams.get(request.team_id)
            if not resolved_team:
                raise HTTPException(
                    status_code=404, detail=f"Team '{request.team_id}' not found"
                )
        else:
            resolved_agent = agent
            resolved_team = team

        if not resolved_agent and not resolved_team:
            raise HTTPException(status_code=400, detail="No agent or team specified")

        async def event_generator() -> AsyncGenerator[bytes, None]:
            if resolved_agent:
                async for chunk in run_agent(
                    resolved_agent,
                    agno_messages,
                    state,
                    encoder,
                    session_id=request.session_id,
                    user_id=request.user_id,
                ):
                    yield chunk
            elif resolved_team:
                async for chunk in run_team(
                    resolved_team,
                    agno_messages,
                    state,
                    encoder,
                    session_id=request.session_id,
                    user_id=request.user_id,
                ):
                    yield chunk

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                HEADERS.STREAM_HEADER: HEADERS.STREAM_HEADER_VALUE,
                "Content-Type": "text/event-stream",
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.get("/status")
    async def status() -> StatusResponse:
        """Health check endpoint."""
        return StatusResponse()

    return router


async def get_session_messages(
    session_id: str,
    agno_api_url: str = "http://localhost:8000",
) -> SessionMessagesResponse:
    """
    Fetch session runs from Agno API and convert to Vercel AI SDK format.

    Args:
        session_id: Agno session ID (must match validation pattern)
        agno_api_url: Base URL for Agno API

    Returns:
        SessionMessagesResponse with converted messages

    Raises:
        HTTPException: If session not found or API error occurs
    """
    # Validate session_id format
    if not SESSION_ID_PATTERN.match(session_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid session_id format",
        )

    client = await HTTPClientManager.get_client()

    try:
        response = await client.get(f"{agno_api_url}/sessions/{session_id}/runs")
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=502,
            detail=f"Error connecting to Agno API: {e}",
        ) from e

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"Error fetching session: {response.text}",
        )

    runs = response.json()

    messages = convert_agno_runs_to_vercel_messages(runs)
    return SessionMessagesResponse(session_id=session_id, messages=messages)


def attach_session_routes(
    router: APIRouter,
    agno_api_url: str = "http://localhost:8000",
    path: str = "/chat/{session_id}",
) -> APIRouter:
    """
    Attach session history routes to a FastAPI router.

    This adds an endpoint to retrieve session history in Vercel AI SDK format.

    Args:
        router: FastAPI APIRouter instance
        agno_api_url: Base URL for Agno API (default: http://localhost:8000)
        path: Endpoint path pattern (default: /chat/{session_id})

    Returns:
        The router with attached routes
    """

    @router.get(path)
    async def get_session(session_id: str) -> SessionMessagesResponse:
        """Get session messages in Vercel AI SDK format."""
        return await get_session_messages(session_id, agno_api_url)

    return router
