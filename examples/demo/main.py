"""
Demo application using vercel-ai-agno.

This example demonstrates how to expose Agno agents and teams
via the Vercel AI SDK interface.

Environment variables:
    API_KEY: Required. API key for the LLM provider.
    API_BASE_URL: Optional. Base URL for API (default: http://localhost:8317).
    PROXY_URL: Optional. HTTP proxy URL for outbound requests.
    DISABLE_SSL_VERIFY: Optional. Set to "true" to disable SSL verification.

Usage:
    # Development mode with auto-reload
    uv run dev

    # Production mode
    uv run start
"""

import logging
import os
import sys
from textwrap import dedent

import httpx
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.google.gemini import Gemini
from agno.models.openai import OpenAIChat
from agno.os import AgentOS
from agno.team import Team
from agno.tools.mcp import MCPTools
from fastapi.middleware.cors import CORSMiddleware
from google.genai.types import HttpOptions
from vercel_ai import VercelAI


def _configure_logging() -> None:
    """Configure logging levels for the application."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s:%(name)s:%(message)s",
    )
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("hpack").setLevel(logging.WARNING)
    logging.getLogger("watchfiles").setLevel(logging.WARNING)


_configure_logging()

# =============================================================================
# Configuration
# =============================================================================

# Required configuration
API_KEY = os.getenv("API_KEY")
if not API_KEY:
    print("ERROR: API_KEY environment variable is required", file=sys.stderr)
    print("Set it with: export API_KEY=your_api_key", file=sys.stderr)
    sys.exit(1)

# Optional configuration with sensible defaults
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8317")
PROXY_URL = os.getenv("PROXY_URL", "")
DISABLE_SSL_VERIFY = os.getenv("DISABLE_SSL_VERIFY", "false").lower() == "true"

# CORS configuration
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

# =============================================================================
# HTTP Client Setup
# =============================================================================

http_client_kwargs: dict = {"timeout": httpx.Timeout(60.0)}
if PROXY_URL:
    http_client_kwargs["proxy"] = PROXY_URL
if DISABLE_SSL_VERIFY:
    http_client_kwargs["verify"] = False

http_client = httpx.AsyncClient(**http_client_kwargs)

# =============================================================================
# Model Configuration
# =============================================================================

# Gemini model with optional proxy support
gemini_http_options_kwargs: dict = {"base_url": API_BASE_URL}
if PROXY_URL:
    gemini_http_options_kwargs["httpx_client"] = httpx.Client(
        proxy=PROXY_URL, verify=not DISABLE_SSL_VERIFY
    )
    gemini_http_options_kwargs["httpx_async_client"] = httpx.AsyncClient(
        proxy=PROXY_URL, verify=not DISABLE_SSL_VERIFY
    )

model_gemini = Gemini(
    id="gemini-2.0-flash",
    api_key=API_KEY,
    client_params={"http_options": HttpOptions(**gemini_http_options_kwargs)},
    generation_config={"thinkingConfig": {"includeThoughts": True}},
)

model_openai = OpenAIChat(
    id="gpt-4o",
    api_key=API_KEY,
    base_url=f"{API_BASE_URL}/v1",
    http_client=http_client,
)

# =============================================================================
# Database
# =============================================================================

db = SqliteDb(db_file="agno.db")

# =============================================================================
# Agents
# =============================================================================

agent = Agent(
    name="Agno Agent",
    model=model_openai,
    instructions=dedent("""\
        You are a helpful AI assistant. Answer questions clearly and concisely.
        When you don't know something, say so rather than making things up.
    """),
    db=db,
    tools=[MCPTools(transport="streamable-http", url="https://docs.agno.com/mcp")],
    add_history_to_context=True,
    markdown=True,
)

researcher = Agent(
    name="Researcher",
    role="Research and gather information",
    model=model_gemini,
    db=db,
    instructions=dedent("""\
        You are a research specialist. Your job is to:
        - Find and analyze information thoroughly
        - Cite sources when possible
        - Present findings in a clear, organized manner
    """),
)

writer = Agent(
    name="Writer",
    role="Write and synthesize content",
    model=model_gemini,
    db=db,
    instructions=dedent("""\
        You are a skilled writer. Your job is to:
        - Create clear, well-structured content
        - Adapt tone and style to the audience
        - Synthesize information into cohesive narratives
    """),
)

reviewer = Agent(
    name="Reviewer",
    role="Review and request improvements",
    model=model_gemini,
    db=db,
    instructions=dedent("""\
        You review work from other team members.
        - If the content needs improvement, specify what needs to be fixed.
        - If the content is good, approve it with "APPROVED".
        - Be constructive and specific in your feedback.
    """),
)

# =============================================================================
# Teams
# =============================================================================

team = Team(
    name="Research Team",
    model=model_gemini,
    members=[researcher, writer],
    db=db,
    instructions=dedent("""\
        Your job is to:
        1. Analyze the user's request
        2. Determine which member is best suited to handle it
        3. Delegate to that member

        Be efficient - delegate directly without unnecessary conversation.
    """),
    delegate_to_all_members=False,
    add_history_to_context=True,
    show_members_responses=True,
    markdown=True,
)

iterative_team = Team(
    name="Iterative Research Team",
    model=model_gemini,
    members=[researcher, writer, reviewer],
    db=db,
    instructions=dedent("""\
        You coordinate a multi-pass research and writing workflow:

        Round 1:
        1. Delegate to Researcher to gather information
        2. Delegate to Writer to create initial content

        Round 2:
        3. Delegate to Reviewer to evaluate the content
        4. If Reviewer requests changes, delegate back to Writer to improve
        5. If Reviewer approves (says "APPROVED"), provide final response to user

        Always complete both rounds before responding to the user.
    """),
    delegate_to_all_members=False,
    add_history_to_context=True,
    show_members_responses=True,
    markdown=True,
)

# =============================================================================
# Application Setup
# =============================================================================

agent_os = AgentOS(
    agents=[agent],
    teams=[team, iterative_team],
    interfaces=[
        VercelAI(agent=agent),
        VercelAI(team=team, prefix="/team"),
        VercelAI(team=iterative_team, prefix="/iterative"),
    ],
)
app = agent_os.get_app()

app.add_middleware(
    CORSMiddleware,  # type: ignore[arg-type]
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Entry Points
# =============================================================================


def dev() -> None:
    """Run the development server with auto-reload."""
    import uvicorn

    uvicorn.run("examples.demo.main:app", host="0.0.0.0", port=8000, reload=True)


def start() -> None:
    """Run the production server."""
    import uvicorn

    uvicorn.run("examples.demo.main:app", host="0.0.0.0", port=8000)
