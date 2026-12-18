"""Routes for the session list: list a project's sessions, continue one, start a new one (R12).

Kept out of app.py: `create_app` only includes the router and wraps its session factory with `indexed`.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from product_desk.agent_session import SessionBusy
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk import transcripts
from product_desk.transcripts import MessagesReader, SessionEntry, TranscriptStore, past_messages

logger = logging.getLogger(__name__)

SessionFactory = Callable[[Project], Any]


class SessionList(BaseModel):
    current: Optional[str]
    state: str
    sessions: List[SessionEntry]


def indexed(factory: SessionFactory, store: TranscriptStore) -> SessionFactory:
    """Every agent session the factory makes records its id and title in the project's index."""
    def make(project: Project) -> Any:
        session = factory(project)
        if hasattr(session, "on_session"):
            session.on_session = lambda sid, title: store.add(project.id, sid, title)
        return session
    return make


def sessions_router(registry: ProjectRegistry, store: TranscriptStore,
                    read_messages: Optional[MessagesReader] = None) -> APIRouter:
    """`read_messages` defaults to the SDK's transcript reader, looked up at call time so tests can swap it."""
    router = APIRouter()

    def project_or_404(pid: str) -> Project:
        try:
            return registry.get(pid)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None

    async def switch(request: Request, project: Project, entry: Optional[SessionEntry]) -> Dict[str, Any]:
        session = registry.session_for(project.id)
        try:
            await session.resume(entry.id if entry else None, entry.title if entry else "")
        except SessionBusy as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        history: List[Dict[str, str]] = []
        note = "New conversation."
        if entry is not None:
            try:
                history = past_messages(await asyncio.to_thread(read_messages or transcripts.sdk_messages, entry.id, project.root))
                note = f"Continuing: {entry.title}. Your next message goes on from here."
            except Exception as exc:                   # the session still continues; only the look-back is missing
                logger.warning("transcript of %s unreadable: %s", entry.id, exc)
                note = f"Continuing: {entry.title}. Earlier messages can't be shown, but Claude remembers them."
        event = {"type": "session_switched", "session_id": entry.id if entry else None,
                 "title": entry.title if entry else "", "history": history, "note": note}
        hub = getattr(request.app.state, "hubs", {}).get(project.id)
        if hub is not None:
            hub.history.clear()                        # a page that reconnects sees the switch, not the old chat
        await session.emit(event)
        return {"ok": True, "session_id": event["session_id"]}

    @router.get("/api/sessions")
    def list_sessions(project: str) -> SessionList:
        p = project_or_404(project)
        session = registry.existing_session(p.id)
        return SessionList(current=getattr(session, "session_id", None), state=getattr(session, "state", "idle"),
                           sessions=store.sessions(p.id))

    @router.post("/api/projects/{pid}/sessions/{sid}/resume")
    async def resume_session(pid: str, sid: str, request: Request) -> Dict[str, Any]:
        p = project_or_404(pid)
        entry = store.get(p.id, sid)                   # only ids the desk recorded reach the agent
        if entry is None:
            raise HTTPException(status_code=404, detail="That session is not in this project's list.")
        return await switch(request, p, entry)

    @router.post("/api/projects/{pid}/sessions/new")
    async def new_session(pid: str, request: Request) -> Dict[str, Any]:
        return await switch(request, project_or_404(pid), None)

    return router
