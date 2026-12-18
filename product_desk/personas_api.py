"""Persona routes (spec-002 R3, R4): list a project's personas, ask one or all about a document or section, stop.
Answers reach the page as `persona_*` events on the project's socket."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from product_desk.ask import AskTarget
from product_desk.claude_cli import resolve as resolve_cli
from product_desk.config import DeskConfigError
from product_desk.documents import DocumentError, DocumentService
from product_desk.personas import (
    CAP_USD, ClientFactory, Emit, Persona, PersonaBusy, PersonaError, PersonaRegistry, PersonaService,
)
from product_desk.projects import Project, ProjectError, ProjectRegistry

logger = logging.getLogger(__name__)


class AskPersona(BaseModel):
    project: str
    role: str = ""                                     # empty for ask_all
    target: Dict[str, Any]                             # an AskTarget from the page; checked below
    question: str = ""


class ProjectOnly(BaseModel):
    project: str


def personas_router(registry: ProjectRegistry, emit_for: Callable[[Project], Emit],
                    client_factory: Optional[ClientFactory] = None) -> APIRouter:
    """`GET /api/personas`, `POST /api/personas/ask`, `POST /api/personas/ask_all`, `POST /api/personas/stop`."""
    router = APIRouter()
    services: Dict[str, PersonaService] = {}

    def project_and_personas(pid: str) -> tuple[Project, List[Persona]]:
        """desk.yaml and the agent files are re-read each time, like the navigator."""
        try:
            project = registry.reload(pid)
            return project, PersonaRegistry(project.root).load(project.config)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (DeskConfigError, PersonaError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    def service(project: Project) -> PersonaService:
        if project.id not in services:
            kwargs: Dict[str, Any] = {"client_factory": client_factory} if client_factory else {}
            cli_path, _ = resolve_cli(registry.prefs.cli)
            services[project.id] = PersonaService(project.root, emit_for(project), cli_path=cli_path, **kwargs)
        return services[project.id]

    def checked_target(project: Project, raw: Dict[str, Any]) -> AskTarget:
        """The page's pick, cleaned; the file must be inside the project; the .md it came from is found here."""
        try:
            target = AskTarget(**{k: v for k, v in raw.items() if k != "source"})
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail="the picked target isn't valid") from exc
        docs = DocumentService(project.root, None, False)
        try:
            shown = docs.resolve(target.file)
        except DocumentError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        target.file = shown.relative_to(docs.project_root).as_posix()
        md = shown.with_suffix(".md")
        if shown.suffix.lower() in (".html", ".htm") and md.is_file():
            target.source = md.relative_to(docs.project_root).as_posix()
        return target

    def start(body: AskPersona, chosen: Callable[[List[Persona]], List[Persona]]) -> Dict[str, Any]:
        project, personas = project_and_personas(body.project)
        target = checked_target(project, body.target)
        picked = chosen(personas)
        if not picked:
            raise HTTPException(status_code=400, detail="this project has no personas (desk.yaml `personas:` is empty)")
        try:
            run_id = service(project).start(picked, target, body.question)
        except PersonaBusy as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        logger.info("asking %s about %s", ", ".join(p.role for p in picked), target.file)
        return {"run_id": run_id, "roles": [p.role for p in picked], "cap_usd": CAP_USD}

    @router.get("/api/personas")
    def list_personas(project: str) -> Dict[str, Any]:
        p, personas = project_and_personas(project)
        running = p.id in services and services[p.id].running
        return {"personas": [x.to_dict() for x in personas], "cap_usd": CAP_USD, "running": running}

    @router.post("/api/personas/ask")
    async def ask_one(body: AskPersona) -> Dict[str, Any]:
        def one(personas: List[Persona]) -> List[Persona]:
            match = [p for p in personas if p.role == body.role]
            if not match:
                raise HTTPException(status_code=404, detail=f"no persona '{body.role}' in this project")
            return match
        return start(body, one)

    @router.post("/api/personas/ask_all")
    async def ask_all(body: AskPersona) -> Dict[str, Any]:
        return start(body, lambda personas: personas)

    @router.post("/api/personas/stop")
    async def stop(body: ProjectOnly) -> Dict[str, Any]:
        try:
            project = registry.get(body.project)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        svc = services.get(project.id)
        return {"stopped": bool(svc and await svc.stop())}

    return router
