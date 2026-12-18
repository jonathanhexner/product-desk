"""Local clients only (R1): address, Host, Origin and, for the WebSocket, the per-launch token."""

from __future__ import annotations

import logging
import secrets
from urllib.parse import parse_qs, urlsplit

from fastapi.responses import PlainTextResponse

__all__ = ["LOCAL_CLIENTS", "LOCAL_HOSTS", "LocalOnly"]

logger = logging.getLogger(__name__)

LOCAL_CLIENTS = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def _header(scope: dict, name: bytes) -> str:
    for key, value in scope.get("headers", []):
        if key == name:
            return value.decode("latin-1")
    return ""


class LocalOnly:
    """ASGI guard in front of every route, HTTP and WebSocket alike.

    Binding to 127.0.0.1 keeps other PCs out; the Host check stops DNS-rebinding pages; the
    Origin check stops other web pages open in the owner's browser; the token stops any local
    page that guessed the port from opening the chat socket (R1, review finding A).
    """

    def __init__(self, app, token: str) -> None:
        self.app = app
        self.token = token

    def refusal(self, scope: dict) -> str:
        client = (scope.get("client") or ("", 0))[0]
        if client not in LOCAL_CLIENTS:
            return "local only"
        host = _header(scope, b"host")
        if urlsplit(f"//{host}").hostname not in LOCAL_HOSTS:
            return "wrong host"
        origin = _header(scope, b"origin")
        if origin and urlsplit(origin).netloc != host:
            return "foreign origin"
        if scope["type"] == "websocket":
            query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
            if not secrets.compare_digest(query.get("t", [""])[0], self.token):
                return "missing token"
        return ""

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        reason = self.refusal(scope)
        if not reason:
            return await self.app(scope, receive, send)
        logger.warning("refused %s %s: %s", scope["type"], scope.get("path"), reason)
        if scope["type"] == "websocket":
            if reason == "missing token":
                # The origin is the desk's own page, so accept and close with 4403 (sending nothing):
                # a close before accept reaches the browser as a bare 1006 and the page can't say why.
                await receive()                                  # websocket.connect
                await send({"type": "websocket.accept"})
            await send({"type": "websocket.close", "code": 4403})
            return
        await PlainTextResponse(reason, status_code=403)(scope, receive, send)
