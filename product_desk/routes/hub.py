"""Per project: the FileWatcher, the sockets that hear it, and the chat events (R6, R8, R9)."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Set

from fastapi import WebSocket

from product_desk.channels.base import ApprovalRequest, MessageChannel
from product_desk.config import CONFIG_RELPATH, DeskConfigError
from product_desk.projects import Project
from product_desk.watcher import Change, FileWatcher, patterns_for

__all__ = ["HISTORY", "ProjectHub"]

logger = logging.getLogger(__name__)

HISTORY = 500                                          # events replayed to a page that (re)connects


class ProjectHub:
    """Per project: the FileWatcher, the sockets that hear it, and the chat events (R6, R8, R9)."""

    def __init__(self, project: Project, interval: float) -> None:
        self.project = project
        self.history: Deque[Dict[str, Any]] = deque(maxlen=HISTORY)
        self.channel: Optional[MessageChannel] = None
        self.remote_turn = False                       # the running turn came from the phone
        self.watcher = FileWatcher(project.root, patterns_for(project.config.navigator, bool(project.config.render), project.config.status_dir))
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
                self.watcher.patterns |= set(patterns_for(config.navigator, bool(config.render), config.status_dir))
            except DeskConfigError:
                pass                                   # the navigator call shows the error
        await self.send_all({"type": "files", "changes": [c.model_dump() for c in changes]})

    async def send_all(self, message: Dict[str, Any]) -> None:
        for ws in list(self.sockets):
            try:
                await ws.send_json(message)
            except Exception:                          # a closed page; it reconnects and gets the history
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
