"""Projects (R4), owner prefs the page may change and the project's roles (W6, R14)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from product_desk.config import DeskConfigError
from product_desk.prefs import PrefsError, PrefsUpdate, page_prefs
from product_desk.projects import ProjectError, ProjectRegistry
from product_desk.routes import plain

__all__ = ["AddProject", "ProjectOut", "projects_router"]


class AddProject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str


class ProjectOut(BaseModel):
    id: str
    name: str
    root: str
    selected: bool
    pending: int
    app: Optional[str] = None        # spec-010: where "Open app" goes, when desk.yaml has app:


def app_url(project: Any) -> Optional[str]:
    """spec-010: where "Open app" goes, once the app has an index.html (no button before there is anything)."""
    app = project.config.app
    if app is None or not (project.root / app.dir / "index.html").is_file():
        return None
    return f"/app/{project.id}/"


def projects_router(registry: ProjectRegistry) -> APIRouter:
    router = APIRouter()

    def projects_out() -> Iterable[ProjectOut]:
        current = registry.selected
        for p in registry.all():
            yield ProjectOut(id=p.id, name=p.name, root=str(p.root),
                             selected=current is not None and p.id == current.id,
                             pending=registry.pending_count(p.id),
                             app=app_url(p))

    @router.get("/api/projects")
    def list_projects() -> list[ProjectOut]:
        return list(projects_out())

    @router.post("/api/projects")
    def add_project(body: AddProject) -> ProjectOut:
        try:
            project = registry.add(Path(body.path))
        except (ProjectError, DeskConfigError, PrefsError) as exc:
            raise plain(exc)
        return next(p for p in projects_out() if p.id == project.id)

    @router.post("/api/projects/{pid}/select")
    def select_project(pid: str) -> ProjectOut:
        try:
            registry.select(pid)
        except ProjectError as exc:
            raise plain(exc, 404)
        return next(p for p in projects_out() if p.id == pid)

    @router.get("/api/prefs")
    def get_prefs() -> Dict[str, Any]:
        return page_prefs(registry.prefs)

    @router.put("/api/prefs")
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

    @router.get("/api/projects/{pid}/roles")
    def project_roles(pid: str) -> Dict[str, Any]:
        """The project's `roles` from desk.yaml (role -> anchor in brief.html)."""
        try:
            p = registry.reload(pid)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DeskConfigError as exc:
            raise plain(exc, 422)
        return {"roles": dict(p.config.roles)}

    return router
