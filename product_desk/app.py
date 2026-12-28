"""FastAPI app: wires the routes (`product_desk/routes/` and the feature routers) to one ProjectRegistry, starts
the phone channel, and puts the local-only guard in front of everything (R1, R4-R11)."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from product_desk.actions import actions_router
from product_desk.agent_session import AgentSession, SessionBusy
from product_desk.channels import ChannelError, make_channel
from product_desk.channels.base import ChannelReply, MessageChannel, pump
from product_desk.claude_cli import resolve as resolve_cli
from product_desk.feedback import feedback_router
from product_desk.personas_api import personas_router
from product_desk.projects import Project, ProjectRegistry
from product_desk.review_api import review_router
from product_desk.routes.chat import chat_router
from product_desk.routes.documents import DOC_SANDBOX, documents_factory, documents_router
from product_desk.routes.guard import LocalOnly
from product_desk.library import library_router
from product_desk.specs_board import specs_router
from product_desk.starter import starter_router
from product_desk.status import status_router
from product_desk.workspace import OpinionRunner, workspace_router
from product_desk.agent_context import desk_context
from product_desk.routes.hub import ProjectHub
from product_desk.routes.projects import projects_router
from product_desk.sessions_api import indexed, sessions_router
from product_desk.transcripts import TranscriptStore

__all__ = ["create_app", "LocalOnly", "ProjectHub", "DOC_SANDBOX", "STATIC"]

logger = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"


def create_app(registry: ProjectRegistry, launch_token: str, watch_interval: float = 1.0,
               channel: Optional[MessageChannel] = None, session_factory=None,
               persona_client_factory=None, opinions_every_s: float = 0.0,
               apps_dir: Optional[Path] = None) -> LocalOnly:
    hubs: Dict[str, ProjectHub] = {}
    state: Dict[str, Any] = {"channel": channel}

    def hub_for(project: Project) -> ProjectHub:
        if project.id not in hubs:
            hubs[project.id] = ProjectHub(project, watch_interval)
            hubs[project.id].channel = state["channel"]
        return hubs[project.id]

    def make_session(project: Project) -> AgentSession:
        hub = hub_for(project)
        cli_path, _ = resolve_cli(registry.prefs.cli)
        return AgentSession(project.root, project.name, hub.emit, watcher=hub.watcher,
                            permission_mode=project.config.permission_mode or registry.prefs.permission_mode, cli_path=cli_path,
                            append_prompt=desk_context(project.root, project.config),
                            allow_commands=tuple(project.config.allow_commands))

    store = TranscriptStore(registry.prefs.path.parent / "sessions")       # session list per project (R12)
    registry.set_session_factory(indexed(session_factory or make_session, store))
    documents_for = documents_factory(registry, hub_for)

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

    opinions = OpinionRunner(registry, lambda p: hub_for(p).emit, lambda p: hub_for(p).watcher.mark_own)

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
        opinions_task = None
        if opinions_every_s > 0:                       # spec-009 R4: off in tests, on when the desk runs
            opinions_task = asyncio.get_running_loop().create_task(opinions.loop(opinions_every_s))
        yield
        if opinions_task is not None:
            opinions_task.cancel()
        if task is not None:
            task.cancel()
        for session in registry.sessions():
            await session.close()

    app = FastAPI(title="product-desk", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.registry = registry
    app.state.launch_token = launch_token
    app.state.hubs = hubs

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.include_router(sessions_router(registry, store))                              # W4, R12
    app.include_router(projects_router(registry))                                     # R4, R14
    app.include_router(starter_router(registry, apps_dir))                            # spec-010 new app + Open app
    app.include_router(specs_router(registry))                                        # spec-012 specs board and spec page
    app.include_router(library_router(registry))                                      # spec-012 architecture, roadmap, reports
    app.include_router(documents_router(registry, hub_for, documents_for))            # R3, R5, R6, spec-003 R4
    app.include_router(chat_router(registry, hub_for, documents_for, answer_any))     # R6, R8-R11, spec-003
    app.include_router(actions_router(registry))                                      # one-click actions (W5, R13)
    app.include_router(personas_router(registry, lambda p: hub_for(p).emit, persona_client_factory))  # spec-002 3.1
    app.include_router(feedback_router(registry, lambda p: hub_for(p).watcher.mark_own))   # spec-002 R5-R8
    app.include_router(review_router(registry, lambda p, path: hub_for(p).watcher.mark_own(path)))   # spec-002 R9-R12
    app.include_router(status_router(registry, lambda p: hub_for(p).watcher.mark_own))   # spec-005 feature pages
    app.include_router(workspace_router(registry, lambda p: hub_for(p).watcher.mark_own, opinions))   # spec-009
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    phone = registry.prefs.phone
    return LocalOnly(app, launch_token, phone.hosts if phone else (), phone.logins if phone else ())
