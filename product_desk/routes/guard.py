"""Local clients only (R1): address, Host, Origin and, for the WebSocket, the launch token.

The owner's own devices may also come in through `tailscale serve` (spec-005): the proxy connects to the
127.0.0.1 socket from 127.0.0.1 or, on Windows, from the device's tailnet address (100.64.0.0/10), with the
desk's tailnet name as Host and the signed-in Tailscale user added, which must be one of the owner's logins.
A tailnet address is accepted only together with that name and login. Funnel (public) requests carry no
Tailscale user, so they are refused.
"""

from __future__ import annotations

import ipaddress
import logging
import secrets
from typing import Iterable
from urllib.parse import parse_qs, urlsplit

from fastapi.responses import PlainTextResponse

__all__ = ["LOCAL_CLIENTS", "LOCAL_HOSTS", "LocalOnly"]

logger = logging.getLogger(__name__)

LOCAL_CLIENTS = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


TAILNET = (ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48"))


def _in_tailnet(client: str) -> bool:
    try:
        ip = ipaddress.ip_address(client)
    except ValueError:
        return False
    return any(ip in net for net in TAILNET)


def _header(scope: dict, name: bytes) -> str:
    for key, value in scope.get("headers", []):
        if key == name:
            return value.decode("latin-1")
    return ""


APP_PREFIX = "/app/"
OPEN_TO_APPS = ("/app/", "/static/")


def from_app_page(scope: dict) -> bool:
    """spec-010: a built app is served at /app/<id>/ on the desk's own origin, so its scripts must not reach the
    desk's API, documents or chat. A browser marks every request with Sec-Fetch-Site; the desk's own requests carry
    a Referer from the desk page. Refuse a browser request (not a page navigation) that comes from an /app/ page
    or hides its Referer. Clients without Sec-Fetch-* (tests, tools on this PC) are judged by the other checks."""
    path = scope.get("path", "")
    if path.startswith(OPEN_TO_APPS) or path == "/app":
        return False
    if not _header(scope, b"sec-fetch-site"):
        return False
    if scope["type"] == "http" and _header(scope, b"sec-fetch-mode") == "navigate":
        return False
    referer = _header(scope, b"referer")
    return not referer or urlsplit(referer).path.startswith(APP_PREFIX)


class LocalOnly:
    """ASGI guard in front of every route, HTTP and WebSocket alike.

    Binding to 127.0.0.1 keeps other PCs out; the Host check stops DNS-rebinding pages; the
    Origin check stops other web pages open in the owner's browser; the token stops any local
    page that guessed the port from opening the chat socket (R1, review finding A).
    """

    def __init__(self, app, token: str, remote_hosts: Iterable[str] = (), remote_logins: Iterable[str] = ()) -> None:
        self.app = app
        self.token = token
        self.remote_hosts = {h.lower().rstrip(".") for h in remote_hosts}
        self.remote_logins = {u.lower() for u in remote_logins}

    def refusal(self, scope: dict) -> str:
        client = (scope.get("client") or ("", 0))[0]
        via_tailnet = bool(self.remote_hosts) and _in_tailnet(client)
        if client not in LOCAL_CLIENTS and not via_tailnet:
            return "local only"
        host = _header(scope, b"host")
        hostname = urlsplit(f"//{host}").hostname or ""
        origin = _header(scope, b"origin")
        origin_host = (urlsplit(origin).hostname or "") if origin else ""
        if hostname in self.remote_hosts or origin_host in self.remote_hosts:
            login = _header(scope, b"tailscale-user-login").lower()
            if not login or login not in self.remote_logins:
                return "not your device"
            if origin and origin_host not in self.remote_hosts:
                return "foreign origin"
        elif via_tailnet or hostname not in LOCAL_HOSTS:
            return "wrong host"
        elif origin and urlsplit(origin).netloc != host:
            return "foreign origin"
        if from_app_page(scope):
            return "app page"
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
