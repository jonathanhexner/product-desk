"""The project WebSocket (R6, R8-R11, spec-003): file changes out; prompt, ask, approve / deny, stop, retry in."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from product_desk.status import StatusError
from product_desk.workspace import feature_context
from product_desk.agent_session import SessionBusy
from product_desk.ask import AskTarget, build_prompt
from product_desk.documents import DocumentError, DocumentService
from product_desk.feedback import revise_note
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.routes.hub import ProjectHub

__all__ = ["chat_router"]

AnswerAny = Callable[[str, bool, str, Optional[Dict[str, str]]], bool]


def chat_router(registry: ProjectRegistry, hub_for: Callable[[Project], ProjectHub],
                documents_for: Callable[[Project], DocumentService], answer_any: AnswerAny) -> APIRouter:
    router = APIRouter()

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
                text = str(msg["text"]).strip()
                about = str(msg.get("about") or "")
                if about:                              # sent from a feature page (spec-009 R8)
                    try:
                        text = feature_context(project, about) + text
                    except StatusError as exc:
                        await ws.send_json({"type": "error", "message": f"Feature chat: {exc}", "retry": False})
                        return
                await registry.session_for(project.id).send(text)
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
                # An Ask turn only answers: the broker denies Edit / Write for it (spec-003 L5).
                await registry.session_for(project.id).send(prompt, read_only=msg.get("mode") == "ask")
        except SessionBusy as exc:
            await ws.send_json({"type": "error", "message": str(exc), "retry": False})
        except ProjectError as exc:
            await ws.send_json({"type": "error", "message": str(exc), "retry": False})

    @router.websocket("/ws/{pid}")
    async def project_socket(ws: WebSocket, pid: str) -> None:
        """File changes, chat events and approvals out; the page's messages in."""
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

    return router
