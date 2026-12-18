"""Navigator and documents (R3, R5, R6): the nav list, document info, the render OK, and the raw file for the
sandboxed frame, with the Ask picker, feedback buttons and role anchor added on the way out."""

from __future__ import annotations

import logging
from typing import Callable

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse, Response

from product_desk.ask import bridge_script, inject_bridge
from product_desk.config import DeskConfigError
from product_desk.documents import DocumentError, DocumentService, RenderNeedsOk, render_key
from product_desk.feedback import feedback_script
from product_desk.layout import inject_role_anchor, is_brief, role_anchor
from product_desk.navigator import NavigatorIndex, NavResult
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.routes import plain
from product_desk.routes.hub import ProjectHub

__all__ = ["DOC_SANDBOX", "documents_factory", "documents_router"]

logger = logging.getLogger(__name__)

# Project files open in the pane get an opaque origin: their scripts (mermaid) run, but they can't
# reach the desk's API, its page or the launch token.
DOC_SANDBOX = "sandbox allow-scripts allow-popups"

HubFor = Callable[[Project], ProjectHub]
DocumentsFor = Callable[[Project], DocumentService]


def documents_factory(registry: ProjectRegistry, hub_for: HubFor) -> DocumentsFor:
    """The project's DocumentService: its render command, whether the owner OK'd it, own writes marked."""
    def documents_for(project: Project) -> DocumentService:
        render = project.config.render
        ok = bool(render) and render_key(project.root, render) in registry.prefs.render_ok
        return DocumentService(project.root, render, ok, on_write=hub_for(project).watcher.mark_own)
    return documents_for


def documents_router(registry: ProjectRegistry, hub_for: HubFor, documents_for: DocumentsFor) -> APIRouter:
    router = APIRouter()

    @router.get("/api/nav")
    def navigator(project: str) -> NavResult:
        try:
            p = registry.reload(project)
        except ProjectError as exc:
            raise plain(exc, 404)
        except DeskConfigError as exc:
            raise plain(exc, 422)
        return NavigatorIndex(p.config).build(p.root)

    @router.get("/api/doc")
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

    @router.post("/api/projects/{pid}/render-ok")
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

    @router.get("/doc/{pid}/{path:path}")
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

    return router
