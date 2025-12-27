"""SSE encoder for Vercel AI SDK stream protocol."""

from __future__ import annotations

import json
from typing import Any


class SSEEncoder:
    """
    Encodes events to Server-Sent Events format.

    Format: data: {json}\n\n
    Termination: data: [DONE]\n\n
    """

    @staticmethod
    def encode(event: dict[str, Any]) -> bytes:
        """Encode a single event to SSE format."""
        payload = json.dumps(event, ensure_ascii=False, default=str)
        return f"data: {payload}\n\n".encode()

    @staticmethod
    def done() -> bytes:
        """Return the stream termination marker."""
        return b"data: [DONE]\n\n"
