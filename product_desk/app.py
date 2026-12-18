"""FastAPI app: projects, navigator, documents, chat and approvals over one WebSocket per project;
local clients only (R1, R4-R11)."""

from __future__ import annotations

import asyncio
import logging
import secrets
from pathlib import Path
from collections import deque
from contextlib import asynccontextmanager
from typing import Any, Deque, Dict, Iterable, List, Optional, Set
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError

from product_desk.actions import actions_router
from product_desk.agent_session import AgentSession, SessionBusy
from product_desk.ask import AskTarget, bridge_script, build_prompt, inject_bridge
from product_desk.channels import ChannelError, make_channel
from product_desk.claude_cli import resolve as resolve_cli
from product_desk.channels.base import ApprovalRequest, ChannelReply, MessageChannel, pump
from product_desk.config import CONFIG_RELPATH, DeskConfigError
from product_desk.feedback import feedback_router, feedback_script, revise_note
from product_desk.documents import Document, DocumentError, DocumentService, RenderNeedsOk, render_key
from product_desk.navigator import NavigatorIndex, NavResult
from product_desk.personas_api import personas_router
from product_desk.layout import inject_role_anchor, is_brief, role_anchor
from product_desk.prefs import PrefsError, PrefsUpdate, page_prefs
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.review_api import review_router
from product_desk.sessions_api import indexed, sessions_router
from product_desk.transcripts import TranscriptStore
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
            if reason == "missing token":
                # The origin is the desk's own page, so accept and close with 4403 (sending nothing):
                # a close before accept reaches the browser as a bare 1006 and the page can't say why.
                await receive()                                  # websocket.connect
                await send({"type": "websocket.accept"})
            await send({"type": "websocket.close", "code": 4403})
            return
        await PlainTextResponse(reason, status_code=403)(scope, receive, send)


class AddProject(BaseModel):
    path: str


HISTORY = 500                                          # events replayed to a page that (re)connects


class ProjectHub:
    """Per project: the FileWatcher, the sockets that hear it, and the chat events (R6, R8, R9)."""

    def __init__(self, project: Project, interval: float) -> None:
        self.project = project
        self.history: Deque[Dict[str, Any]] = deque(maxlen=HISTORY)
        self.channel: Optional[MessageChannel] = None
        self.remote_turn = False                       # the running turn came from the phone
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
        await self.send_all({"type": "files", "changes": [c.model_dump() for c in changes]})

    async def send_all(self, message: Dict[str, Any]) -> None:
        for ws in list(self.sockets):
            try:
                await ws.send_json(message)
            except Exception:
                self.sockets.discard(ws)

    async def emit(self, event: Dict[str, Any]) -> None:
        """An agent event: kept for pages that reconnect, sent to every page, approvals also to the phone."""
        if event["type"] == "turn_start":
            self.history.clear()                       # the pane shows the current turn and what follows
        self.history.append(event)
        await self.send_all(event)
        if self.channel is None:
            return
        try:
            if event["type"] == "approval":
                fields = {k: v for k, v in event.items() if k != "type"}
                await self.channel.send_approval(ApprovalRequest(**fields))
            elif event["type"] in ("turn_done", "error") and self.remote_turn:
                self.remote_turn = False
                if event["type"] == "error":
                    await self.channel.send_text(f"[{self.project.name}] {event['message']}")
                else:
                    cost = event.get("cost_usd")
                    note = "stopped" if event.get("stopped") else "done"
                    await self.channel.send_text(f"[{self.project.name}] Turn {note}" + (f" (~${cost:.2f} estimate)" if cost else ""))
        except Exception as exc:                       # the page still works when the phone doesn't
            logger.warning("channel send failed: %s", exc)


class ProjectOut(BaseModel):
    id: str
    name: str
    root: str
    selected: bool
    pending: int


def create_app(registry: ProjectRegistry, launch_token: str, watch_interval: float = 1.0,
               channel: Optional[MessageChannel] = None, session_factory=None,
               persona_client_factory=None) -> FastAPI:
    hubs: Dict[str, ProjectHub] = {}
    state: Dict[str, Any] = {"channel": channel}

    def make_session(project: Project) -> AgentSession:
        hub = hub_for(project)
        cli_path, _ = resolve_cli(registry.prefs.cli)
        return AgentSession(project.root, project.name, hub.emit, watcher=hub.watcher,
                            permission_mode=registry.prefs.permission_mode, cli_path=cli_path)

    store = TranscriptStore(registry.prefs.path.parent / "sessions")       # session list per project (R12)
    registry.set_session_factory(indexed(session_factory or make_session, store))

    def answer_any(request_id: str, allow: bool, text: str = "", answers: Optional[Dict[str, str]] = None) -> bool:
        """An answer from the page or the phone; the first one wins across every project."""
        for session in registry.sessions():
            if any(r.request_id == request_id for r in session.broker.pending()):
                return session.broker.answer(request_id, allow, text, answers)
        return False

    async def remote(reply: ChannelReply) -> str:
        """/ask, /status, /stop from the phone act on the selected project."""
        project = registry.selected
        if project is None:
            return "No project is open on the desk."
        if reply.kind == "ask":
            session = registry.session_for(project.id)
            try:
                hub_for(project).remote_turn = True
                await session.send(reply.text)
            except SessionBusy as exc:
                return f"[{project.name}] {exc}"
            return f"[{project.name}] Sent. You'll get approvals here and a note when the turn ends."
        if reply.kind == "stop":
            session = registry.existing_session(project.id)
            if session is None or session.state != "running":
                return f"[{project.name}] Nothing is running."
            await session.interrupt()
            return f"[{project.name}] Stopping."
        if reply.text == "help":
            return "Commands: /ask <prompt>, /status, /stop. Approvals arrive with buttons."
        lines = []
        for p in registry.all():
            s = registry.existing_session(p.id)
            mark = " (open)" if p.id == project.id else ""
            lines.append(f"{p.name}{mark}: {s.state if s else 'no chat yet'}, {registry.pending_count(p.id)} waiting")
        return "\n".join(lines)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if state["channel"] is None:
            try:
                state["channel"] = make_channel(registry.prefs)
            except ChannelError as exc:
                logger.error("%s", exc)
        task = None
        if state["channel"] is not None:
            for hub in hubs.values():
                hub.channel = state["channel"]
            task = asyncio.get_running_loop().create_task(pump(state["channel"], answer_any, remote))
            logger.info("message channel on: %s", state["channel"].name)
        yield
        if task is not None:
            task.cancel()
        for session in registry.sessions():
            await session.close()

    app = FastAPI(title="product-desk", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.registry = registry
    app.state.launch_token = launch_token
    app.state.hubs = hubs
    app.include_router(sessions_router(registry, store))

    def hub_for(project: Project) -> ProjectHub:
        if project.id not in hubs:
            hubs[project.id] = ProjectHub(project, watch_interval)
            hubs[project.id].channel = state["channel"]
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

    # --- Layouts and roles (W6, R14) ---------------------------------------------------------
    @app.get("/api/prefs")
    def get_prefs() -> Dict[str, Any]:
        return page_prefs(registry.prefs)

    @app.put("/api/prefs")
    def put_prefs(body: PrefsUpdate) -> Dict[str, Any]:
        """Layout, role and pinned items only; other prefs can't be changed from the page."""
        for pid in (body.pinned or {}):
            try:
                registry.get(pid)
            except ProjectError as exc:
                raise plain(exc, 404)
        body.apply(registry.prefs)
        registry.prefs.save()
        return page_prefs(registry.prefs)

    @app.get("/api/projects/{pid}/roles")
    def project_roles(pid: str) -> Dict[str, Any]:
        """The project's `roles` from desk.yaml (role -> anchor in brief.html)."""
        try:
            p = registry.reload(pid)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DeskConfigError as exc:
            raise plain(exc, 422)
        return {"roles": dict(p.config.roles)}

    @app.get("/doc/{pid}/{path:path}")
    def raw_document(pid: str, path: str) -> Response:
        try:
            p = registry.get(pid)
            file = documents_for(p).resolve(path)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DocumentError as exc:
            raise plain(exc, 404)
        headers = {"Content-Security-Policy": DOC_SANDBOX, "Cache-Control": "no-store"}
        if file.suffix.lower() in (".html", ".htm"):
            # The Ask picker is added on the way out (spec-003 R4); surrogateescape keeps every byte as it was.
            html = file.read_bytes().decode("utf-8", errors="surrogateescape")
            html = inject_bridge(html, bridge_script() + "\n" + feedback_script())   # + spec-002 feedback buttons
            anchor = role_anchor(p.config.roles, registry.prefs.role) if is_brief(path) else None
            if anchor:                                 # W6: briefs open at the owner's role (R14)
                html = inject_role_anchor(html, anchor)
            body = html.encode("utf-8", errors="surrogateescape")
            return Response(body, headers=headers, media_type="text/html")
        media = "text/plain; charset=utf-8" if file.suffix.lower() == ".md" else None
        return FileResponse(file, headers=headers, media_type=media)

    def ask_prompt(project: Project, msg: Dict[str, Any]) -> str:
        """The prompt for an `ask` message: target checked, source .md found by the server (spec-003 R6-R8)."""
        mode = msg.get("mode")
        words = str(msg.get("words", "")).strip()
        if mode not in ("ask", "edit") or not words:
            raise ValueError("type a question or a change first")
        raw = msg.get("target") if isinstance(msg.get("target"), dict) else {}
        target = AskTarget(**{k: v for k, v in raw.items() if k != "source"})
        docs = documents_for(project)
        shown = docs.resolve(target.file)              # inside the project, or DocumentError
        target.file = shown.relative_to(docs.project_root).as_posix()
        md = shown.with_suffix(".md")
        if shown.suffix.lower() in (".html", ".htm") and md.is_file():
            target.source = md.relative_to(docs.project_root).as_posix()
        return build_prompt(target, mode, words) + (revise_note(docs.project_root, shown) if mode == "edit" else "")

    async def handle(project: Project, msg: Dict[str, Any], ws: WebSocket) -> None:
        """One message from the page: prompt, ask (spec-003), approve / deny, stop, retry."""
        kind = msg.get("type")
        try:
            if kind == "prompt" and str(msg.get("text", "")).strip():
                await registry.session_for(project.id).send(str(msg["text"]).strip())
            elif kind in ("approve", "deny"):
                answers = msg.get("answers") if isinstance(msg.get("answers"), dict) else None
                if not answer_any(str(msg.get("request_id", "")), kind == "approve", "", answers):
                    await ws.send_json({"type": "answered", "request_id": msg.get("request_id")})
            elif kind == "stop":
                session = registry.existing_session(project.id)
                if session is not None:
                    await session.interrupt()
            elif kind == "retry":
                await registry.session_for(project.id).retry()
            elif kind == "ask":
                try:
                    prompt = ask_prompt(project, msg)
                except (ValidationError, DocumentError, ValueError) as exc:
                    detail = "the picked target isn't valid" if isinstance(exc, ValidationError) else str(exc)
                    await ws.send_json({"type": "error", "message": f"Ask: {detail}", "retry": False})
                    return
                await registry.session_for(project.id).send(prompt)
        except SessionBusy as exc:
            await ws.send_json({"type": "error", "message": str(exc), "retry": False})
        except ProjectError as exc:
            await ws.send_json({"type": "error", "message": str(exc), "retry": False})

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
        session = registry.existing_session(pid)
        await ws.send_json({"type": "hello", "project": pid, "state": session.state if session else "idle"})
        for event in list(hub.history):
            await ws.send_json(event)
        if session is not None:                        # approvals that are still waiting
            for request in session.broker.pending():
                if not any(e.get("request_id") == request.request_id for e in hub.history):
                    await ws.send_json({"type": "approval", **request.to_dict()})
        try:
            while True:
                await handle(project, await ws.receive_json(), ws)
        except (WebSocketDisconnect, RuntimeError, ValueError):
            pass
        finally:
            hub.sockets.discard(ws)
            hub.stop_if_idle()

    app.include_router(actions_router(registry))     # one-click actions (W5, R13)
    app.include_router(personas_router(registry, lambda p: hub_for(p).emit, persona_client_factory))  # spec-002 3.1
    app.include_router(feedback_router(registry, lambda p: hub_for(p).watcher.mark_own))   # spec-002 R5-R8
    app.include_router(review_router(registry, lambda p, path: hub_for(p).watcher.mark_own(path)))   # spec-002 R9-R12
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return LocalOnly(app, launch_token)
