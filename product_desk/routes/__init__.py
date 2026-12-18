"""The desk's HTTP and WebSocket routes, one module per area; `product_desk.app.create_app` wires them together.

guard: the local-only ASGI guard; hub: per-project file watcher, sockets and chat history; projects: projects,
prefs and roles; documents: navigator and documents; chat: the project WebSocket (chat, Ask, approvals, stop).
"""

from __future__ import annotations

from fastapi import HTTPException


def plain(exc: Exception, status: int = 400) -> HTTPException:
    """An error the page shows as is: the exception's own words, no stack trace."""
    return HTTPException(status_code=status, detail=str(exc))
