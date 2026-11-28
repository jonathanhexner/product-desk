"""FastAPI app: projects, navigator, one WebSocket per project; local clients only (R1, R4)."""

from __future__ import annotations

import logging
import secrets
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from product_desk.config import DeskConfigError
from product_desk.navigator import NavigatorIndex, NavResult
from product_desk.prefs import PrefsError
from product_desk.projects import ProjectError, ProjectRegistry

logger = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"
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
            await send({"type": "websocket.close", "code": 4403})
            return
        await PlainTextResponse(reason, status_code=403)(scope, receive, send)


class AddProject(BaseModel):
    path: str


class ProjectOut(BaseModel):
    id: str
    name: str
    root: str
    selected: bool
    pending: int


def create_app(registry: ProjectRegistry, launch_token: str) -> FastAPI:
    app = FastAPI(title="product-desk", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.registry = registry
    app.state.launch_token = launch_token

    def projects_out() -> Iterable[ProjectOut]:
        current = registry.selected
        for p in registry.all():
            yield ProjectOut(id=p.id, name=p.name, root=str(p.root),
                             selected=current is not None and p.id == current.id,
                             pending=registry.pending_count(p.id))

    def plain(exc: Exception, status: int = 400) -> HTTPException:
        return HTTPException(status_code=status, detail=str(exc))

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/projects")
    def list_projects() -> list[ProjectOut]:
        return list(projects_out())

    @app.post("/api/projects")
    def add_project(body: AddProject) -> ProjectOut:
        try:
            project = registry.add(Path(body.path))
        except (ProjectError, DeskConfigError, PrefsError) as exc:
            raise plain(exc)
        return next(p for p in projects_out() if p.id == project.id)

    @app.post("/api/projects/{pid}/select")
    def select_project(pid: str) -> ProjectOut:
        try:
            registry.select(pid)
        except ProjectError as exc:
            raise plain(exc, 404)
        return next(p for p in projects_out() if p.id == pid)

    @app.get("/api/nav")
    def navigator(project: str) -> NavResult:
        try:
            p = registry.reload(project)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DeskConfigError as exc:
            raise plain(exc, 422)
        return NavigatorIndex(p.config).build(p.root)

    @app.websocket("/ws/{pid}")
    async def project_socket(ws: WebSocket, pid: str) -> None:
        # W1: the guarded channel exists; chat, approvals and file changes arrive in W2-W3.
        await ws.accept()
        await ws.send_json({"type": "hello", "project": pid})
        await ws.close()

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return LocalOnly(app, launch_token)
