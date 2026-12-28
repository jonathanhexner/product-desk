"""A project's library (spec-012): how the system works, the roadmap, and reports of what was done.

Found from what the repo already has: `arch/views.yaml` when the project keeps one, else architecture-looking files;
reports from `reports/`, `.desk/reports/` and dated or report-named pages under `docs/`. Nothing is copied or stored.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from product_desk.config import DeskConfigError
from product_desk.projects import Project, ProjectError, ProjectRegistry

__all__ = ["Doc", "Library", "library", "library_router"]

logger = logging.getLogger(__name__)

GROUPS = [("system", "The whole system", ("system", "deploy", "modules")),
          ("parts", "Its parts", ("subsystem",)),
          ("flows", "How things flow", ("flow", "sequence", "state", "pipeline")),
          ("data", "Data, contracts and classes", ("data", "contract", "classes", "class", "deps")),
          ("decisions", "Decisions made", ("adr",)),
          ("mocks", "Screens and mocks", ("mock",))]
DOC_EXT = (".md", ".html", ".htm")
REPORT_WORDS = re.compile(r"report|status|review|analysis|audit|overnight|results|summary|retro", re.I)
NOT_REPORTS = re.compile(r"checklist|template|readme|changes_log|roadmap|claude", re.I)
DATE = re.compile(r"(20\d\d-\d\d-\d\d)")
MAX_REPORTS = 60
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "archive", "_archive"}


class Doc(BaseModel):
    title: str
    file: str
    kind: str = ""
    date: str = ""
    fresh: str = ""                    # views only: "" current, else why it may be out of date


class Group(BaseModel):
    id: str
    title: str
    docs: List[Doc] = Field(default_factory=list)


class Library(BaseModel):
    architecture: List[Group] = Field(default_factory=list)
    plans: List[Doc] = Field(default_factory=list)
    reports: List[Doc] = Field(default_factory=list)
    key_view: str = ""                 # the system picture, drawn on top of "How it works"


def _title(path: Path) -> str:
    name = DATE.sub("", path.stem).strip("_- ")
    return re.sub(r"[_-]+", " ", name).strip().capitalize() or path.stem


def _date(project: Project, path: Path) -> str:
    m = DATE.search(path.as_posix())
    if m:
        return m.group(1)
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
    except OSError:
        return ""


def _rel(project: Project, path: Path) -> str:
    return path.relative_to(project.root).as_posix()


def _architecture(project: Project) -> tuple[List[Group], str]:
    from product_desk.views import INDEX, ViewsError, ViewsIndex, stale_views
    groups = {gid: Group(id=gid, title=title) for gid, title, _ in GROUPS}
    other = Group(id="other", title="More")
    key = ""
    try:
        index = ViewsIndex.load(project.root) if (project.root / INDEX).is_file() else None
    except (ViewsError, OSError, ValueError):
        index = None
    if index is not None:
        try:
            fresh = stale_views(project.root, index)
        except (ViewsError, OSError):
            fresh = {}
        for v in index.views:
            if v.kind == "prd" or not (project.root / v.file).is_file():
                continue
            gid = next((g for g, _, kinds in GROUPS if v.kind in kinds), "")
            (groups[gid] if gid else other).docs.append(Doc(title=v.title or v.file, file=v.file, kind=v.kind,
                                                            date=_date(project, project.root / v.file),
                                                            fresh=fresh.get(v.id, "")))
            if v.kind == "system" and not key:
                key = v.file
    else:                                                    # no views index: architecture-looking files
        seen = set()
        for pattern in ("*ARCHITECTURE*.md", "docs/architecture/*", "docs/arch/*", "arch/*.md", "arch/**/*.md",
                        "docs/*architecture*", "docs/*ARCHITECTURE*"):
            for path in sorted(project.root.glob(pattern)):
                if path.suffix.lower() not in DOC_EXT or not path.is_file() or path in seen:
                    continue
                seen.add(path)
                other.docs.append(Doc(title=_title(path), file=_rel(project, path), date=_date(project, path)))
        other.docs.sort(key=lambda d: d.date, reverse=True)
        other.title = "Architecture documents"
    out = [g for g in groups.values() if g.docs] + ([other] if other.docs else [])
    return out, key


def _plans(project: Project) -> List[Doc]:
    out, seen = [], set()
    for pattern in ("ROADMAP.md", "ROADMAP.html", "docs/roadmap*", "docs/ROADMAP*", "HANDOFF.md", "docs/*PLAN*.md"):
        for path in sorted(project.root.glob(pattern)):
            stem = path.stem.lower()
            if path.suffix.lower() in DOC_EXT and path.is_file() and stem not in seen:
                seen.add(stem)                               # ROADMAP.md and ROADMAP.html: one entry, the first
                out.append(Doc(title=_title(path), file=_rel(project, path), date=_date(project, path)))
    return out[:12]


def _report_file(folder: Path) -> Path | None:
    for name in ("index.html", "report.html", "README.md", "report.md", "summary.md"):
        if (folder / name).is_file():
            return folder / name
    pages = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in DOC_EXT)
    return pages[0] if pages else None


def _reports(project: Project) -> List[Doc]:
    out: Dict[str, Doc] = {}
    for base in ("reports", ".desk/reports", "docs/reports"):
        root = project.root / base
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if entry.name in SKIP_DIRS or entry.name.startswith("."):
                continue
            page = _report_file(entry) if entry.is_dir() else (entry if entry.suffix.lower() in DOC_EXT else None)
            if page is not None:
                out[_rel(project, page)] = Doc(title=_title(entry), file=_rel(project, page), date=_date(project, entry))
    for path in list(project.root.glob("docs/*")) + list(project.root.glob("*")):
        if path.is_file() and path.suffix.lower() in DOC_EXT and (REPORT_WORDS.search(path.stem) or DATE.search(path.stem)):
            if NOT_REPORTS.search(path.stem):
                continue
            out.setdefault(_rel(project, path), Doc(title=_title(path), file=_rel(project, path), date=_date(project, path)))
    return sorted(out.values(), key=lambda d: d.date, reverse=True)[:MAX_REPORTS]


def library(project: Project) -> Library:
    arch, key = _architecture(project)
    return Library(architecture=arch, plans=_plans(project), reports=_reports(project), key_view=key)


def library_router(registry: ProjectRegistry) -> APIRouter:
    router = APIRouter()

    @router.get("/api/library")
    def get_library(project: str) -> Library:
        try:
            return library(registry.reload(project))
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DeskConfigError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router
