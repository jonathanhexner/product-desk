"""Known projects, the selected one, and one agent session per project (R4)."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from product_desk.config import DeskConfig
from product_desk.prefs import Prefs

logger = logging.getLogger(__name__)

# The app plugs in AgentSession; tests may use any object with an optional `pending_count()`.
SessionFactory = Callable[["Project"], Any]


class ProjectError(ValueError):
    """A project problem, worded for the owner."""


@dataclass
class Project:
    id: str
    root: Path
    config: DeskConfig

    @property
    def name(self) -> str:
        return self.config.name or self.root.name


def project_id(root: Path) -> str:
    digest = hashlib.sha1(str(root.resolve()).lower().encode("utf-8")).hexdigest()[:6]
    slug = "".join(c if c.isalnum() else "-" for c in root.name.lower()).strip("-") or "project"
    return f"{slug}-{digest}"


class ProjectRegistry:
    def __init__(self, prefs: Prefs, session_factory: Optional[SessionFactory] = None) -> None:
        self.prefs = prefs
        self._session_factory = session_factory
        self._projects: Dict[str, Project] = {}
        self._sessions: Dict[str, Any] = {}
        for folder in list(prefs.projects):
            try:
                self._register(Path(folder))
            except ProjectError as exc:
                logger.warning("skipping saved project: %s", exc)

    def _register(self, folder: Path) -> Project:
        root = folder.expanduser().resolve()
        if not root.is_dir():
            raise ProjectError(f"project folder not found: {folder}")
        pid = project_id(root)
        if pid not in self._projects:
            self._projects[pid] = Project(id=pid, root=root, config=DeskConfig.load(root))
        return self._projects[pid]

    def add(self, path: Path) -> Project:
        project = self._register(path)
        if str(project.root) not in self.prefs.projects:
            self.prefs.projects.append(str(project.root))
            self.prefs.save()
        return project

    def all(self) -> List[Project]:
        return list(self._projects.values())

    def get(self, pid: str) -> Project:
        try:
            project = self._projects[pid]
        except KeyError:
            raise ProjectError(f"unknown project: {pid}") from None
        if not project.root.is_dir():
            raise ProjectError(f"project folder is gone: {project.root}")
        return project

    def reload(self, pid: str) -> Project:
        """Re-read desk.yaml (after it changed on disk)."""
        project = self.get(pid)
        project.config = DeskConfig.load(project.root)
        return project

    def select(self, pid: str) -> Project:
        project = self.get(pid)
        self.prefs.selected = pid
        self.prefs.save()
        return project

    @property
    def selected(self) -> Optional[Project]:
        if self.prefs.selected in self._projects:
            return self._projects[self.prefs.selected]
        return next(iter(self._projects.values()), None)

    def set_session_factory(self, factory: SessionFactory) -> None:
        self._session_factory = factory

    def existing_session(self, pid: str) -> Any:
        return self._sessions.get(pid)

    def sessions(self) -> List[Any]:
        return list(self._sessions.values())

    def session_for(self, pid: str) -> Any:
        """One session per project, created on first use and never shared."""
        project = self.get(pid)
        if pid not in self._sessions:
            if self._session_factory is None:
                raise ProjectError("chat is not available yet (spec-001 W3)")
            self._sessions[pid] = self._session_factory(project)
        return self._sessions[pid]

    def pending_count(self, pid: str) -> int:
        """Approvals waiting in a project's session; feeds the switcher badge."""
        session = self._sessions.get(pid)
        counter = getattr(session, "pending_count", None)
        return int(counter()) if callable(counter) else 0
