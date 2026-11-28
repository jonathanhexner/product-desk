"""FastAPI app: projects, navigator, documents, one WebSocket per project; local clients only (R1, R4-R6)."""

from __future__ import annotations

import asyncio
import logging
import secrets
from pathlib import Path
from typing import Dict, Iterable, List, Set
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from product_desk.config import CONFIG_RELPATH, DeskConfigError
from product_desk.documents import Document, DocumentError, DocumentService, RenderNeedsOk, render_key
from product_desk.navigator import NavigatorIndex, NavResult
from product_desk.prefs import PrefsError
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.watcher import Change, FileWatcher, patterns_for

logger = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"
LOCAL_CLIENTS = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
# Project files open in the pane get an opaque origin: their scripts (mermaid) run, but they can't
# reach the desk's API, its page or the launch token.
DOC_SANDBOX = "sandbox allow-scripts allow-popups"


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


class ProjectHub:
    """One FileWatcher per project and the sockets that hear its changes (R6)."""

    def __init__(self, project: Project, interval: float) -> None:
        self.project = project
        self.watcher = FileWatcher(project.root, patterns_for(project.config.navigator, bool(project.config.render)))
        self.sockets: Set[WebSocket] = set()
        self.interval = interval
        self.task: "asyncio.Task[None] | None" = None

    def start(self) -> None:
        if self.task is None or self.task.done():
            self.task = asyncio.get_running_loop().create_task(self.watcher.run(self.broadcast, self.interval))

    def stop_if_idle(self) -> None:
        if not self.sockets and self.task is not None:
            self.task.cancel()
            self.task = None

    async def broadcast(self, changes: List[Change]) -> None:
        if any(c.path == CONFIG_RELPATH.as_posix() for c in changes):
            try:
                config = self.project.config.load(self.project.root)
                self.watcher.patterns |= set(patterns_for(config.navigator, bool(config.render)))
            except DeskConfigError:
                pass                                   # the navigator call shows the error
        message = {"type": "files", "changes": [c.model_dump() for c in changes]}
        for ws in list(self.sockets):
            try:
                await ws.send_json(message)
            except Exception:
                self.sockets.discard(ws)


class ProjectOut(BaseModel):
    id: str
    name: str
    root: str
    selected: bool
    pending: int


def create_app(registry: ProjectRegistry, launch_token: str, watch_interval: float = 1.0) -> FastAPI:
    app = FastAPI(title="product-desk", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.registry = registry
    app.state.launch_token = launch_token
    hubs: Dict[str, ProjectHub] = {}
    app.state.hubs = hubs

    def hub_for(project: Project) -> ProjectHub:
        if project.id not in hubs:
            hubs[project.id] = ProjectHub(project, watch_interval)
        return hubs[project.id]

    def documents_for(project: Project) -> DocumentService:
        render = project.config.render
        ok = bool(render) and render_key(project.root, render) in registry.prefs.render_ok
        return DocumentService(project.root, render, ok, on_write=hub_for(project).watcher.mark_own)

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

    @app.get("/api/doc")
    def document(project: str, path: str):
        try:
            p = registry.reload(project)
            doc = documents_for(p).document(path)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DeskConfigError as exc:
            raise plain(exc, 422)
        except RenderNeedsOk as exc:
            return JSONResponse({"detail": str(exc), "command": exc.command}, status_code=409)
        except DocumentError as exc:
            raise plain(exc)
        watcher = hub_for(p).watcher
        watcher.watch(doc.path)
        watcher.watch(doc.shown)
        return doc

    @app.post("/api/projects/{pid}/render-ok")
    def allow_render(pid: str) -> dict:
        """The owner's one-time OK for this project's render command (R5)."""
        try:
            p = registry.reload(pid)
        except ProjectError as exc:
            raise plain(exc, 404)
        if not p.config.render:
            raise plain(ValueError("this project has no render command"))
        key = render_key(p.root, p.config.render)
        if key not in registry.prefs.render_ok:
            registry.prefs.render_ok.append(key)
            registry.prefs.save()
            logger.info("render command allowed for %s", p.root)
        return {"ok": True, "command": p.config.render}

    @app.get("/doc/{pid}/{path:path}")
    def raw_document(pid: str, path: str) -> FileResponse:
        try:
            p = registry.get(pid)
            file = documents_for(p).resolve(path)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DocumentError as exc:
            raise plain(exc, 404)
        headers = {"Content-Security-Policy": DOC_SANDBOX, "Cache-Control": "no-store"}
        media = "text/plain; charset=utf-8" if file.suffix.lower() == ".md" else None
        return FileResponse(file, headers=headers, media_type=media)

    @app.websocket("/ws/{pid}")
    async def project_socket(ws: WebSocket, pid: str) -> None:
        """File changes now (W2); chat, approvals and stop arrive in W3."""
        try:
            project = registry.get(pid)
        except ProjectError:
            await ws.close(code=4404)
            return
        await ws.accept()
        hub = hub_for(project)
        hub.sockets.add(ws)
        hub.start()
        await ws.send_json({"type": "hello", "project": pid})
        try:
            while True:
                await ws.receive_json()               # W3 handles chat messages here
        except (WebSocketDisconnect, RuntimeError, ValueError):
            pass
        finally:
            hub.sockets.discard(ws)
            hub.stop_if_idle()

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return LocalOnly(app, launch_token)
