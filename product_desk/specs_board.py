"""A project's specs as the desk shows them (spec-012): status line, requirements done, last change, diagrams.

Read straight from the repo (`specs/*/spec.md`, `prds/*/prd.md`) and git, so a project without feature pages still
gets true counts. An open spec that hasn't changed in `ACTIVE_DAYS` is stalled, whatever its status line says.
"""

from __future__ import annotations

import logging
import re
import subprocess
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from product_desk.config import DeskConfigError
from product_desk.projects import Project, ProjectError, ProjectRegistry

__all__ = ["ACTIVE_DAYS", "SpecItem", "SpecPage", "lane", "spec_items", "spec_page", "specs_router"]

logger = logging.getLogger(__name__)

ACTIVE_DAYS = 30
PATTERNS = ("specs/*/spec.md", "prds/*/prd.md")
OPEN_LANES = ("plan", "doing", "review")
# Lanes in plan order; a status goes to the lane whose keyword appears first in it (same words as home.js).
LANES: List[Tuple[str, Tuple[str, ...]]] = [
    ("plan", ("draft", "proposed", "planned", "todo", "to do", "idea", "awaiting", "not started", "backlog")),
    ("doing", ("in progress", "progress", "partial", "building", "wip", "started", "active", "ongoing")),
    ("review", ("review", "testing", "verify")),
    ("done", ("implemented", "shipped", "done", "complete", "merged", "live", "released", "accepted")),
    ("parked", ("parked", "superseded", "dropped", "waived", "cancel", "rejected", "on hold", "deferred")),
]
_STATUS = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?Status(?:\*\*)?\s*:?\s*(?:\*\*)?\s*:?\s*(.+)$", re.I)
_DONE, _PART, _TODO = "●✅", "◐", "○"


class SpecItem(BaseModel):
    folder: str                        # project-relative folder, e.g. specs/012-honest-workspace
    path: str                          # the spec file
    number: str = ""
    title: str
    status: str = ""
    short: str = ""                    # the status line's first words ("In Progress"), for chips
    lane: str = "other"
    changed: str = ""                  # YYYY-MM-DD of the newest commit touching the folder
    days: Optional[int] = None         # days since then
    stalled: bool = False
    req_done: int = 0
    req_part: int = 0
    req_total: int = 0


class Requirement(BaseModel):
    id: str
    state: str                         # done | part | todo
    text: str
    check: str = ""


class Diagram(BaseModel):
    title: str
    code: str


class SpecPage(BaseModel):
    item: SpecItem
    objective: str = ""
    requirements: List[Requirement] = Field(default_factory=list)
    diagrams: List[Diagram] = Field(default_factory=list)


def lane(status: str) -> str:
    s = re.sub(r"[*_`]", "", status.lower())
    best, at = "other", len(s) + 1
    for lid, words in LANES:
        for w in words:
            i = s.find(w)
            if 0 <= i < at:
                best, at = lid, i
    return best


def _plain(text: str) -> str:
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]*)\*\*", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(text.split())


def _short(status: str) -> str:
    return re.split(r"\s+[·—–(]\s*|\s+-\s+|[;,:]\s", status, maxsplit=1)[0][:40]


def _cells(row: str) -> List[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


def _state(cells: List[str]) -> str:
    for c in cells:
        if any(ch in c for ch in _DONE):
            return "done"
        if _PART in c:
            return "part"
        if _TODO in c:
            return "todo"
    return ""


def _parse(text: str) -> Dict:
    """Title, status line, requirements (rows with ● ◐ ○ under a Requirements heading), objective, diagrams."""
    title, status, objective = "", "", ""
    reqs: List[Requirement] = []
    diagrams: List[Diagram] = []
    heading, fence, code, in_reqs, obj_lines = "", None, [], False, []
    for n, line in enumerate(text.splitlines()):
        if fence is not None:
            if line.strip().startswith("```"):
                if fence == "mermaid" and code:
                    diagrams.append(Diagram(title=heading or "Diagram", code="\n".join(code)))
                fence, code = None, []
            else:
                code.append(line)
            continue
        m = re.match(r"^\s*```\s*(\w*)", line)
        if m:
            fence = m.group(1).lower()
            continue
        h = re.match(r"^(#{1,6})\s+(.*)", line)
        if h:
            if not title and len(h.group(1)) == 1:
                title = _plain(h.group(2))
            heading = re.sub(r"^\d+[a-z]?[.)]?\s+", "", _plain(h.group(2)), count=1) if len(h.group(1)) > 1 else heading
            in_reqs = bool(re.search(r"requirement|acceptance", h.group(2), re.I))
            continue
        if not status and n < 60:
            s = _STATUS.match(line)
            if s:
                status = _plain(s.group(1)).strip("* ")
                continue
        if heading and re.search(r"objective|purpose|problem|summary|goal", heading, re.I) and not objective:
            if line.strip() and not line.startswith(("|", ">", "<!--")):
                obj_lines.append(line.strip())
            elif obj_lines:
                objective = _plain(" ".join(obj_lines))
        if in_reqs and line.lstrip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            cells = _cells(line)
            st = _state(cells)
            if st and cells:
                text_cells = [c for c in cells[1:] if c and not any(ch in c for ch in _DONE + _PART + _TODO)]
                reqs.append(Requirement(id=_plain(cells[0]), state=st, text=_plain(text_cells[0]) if text_cells else "",
                                        check=_plain(text_cells[1]) if len(text_cells) > 1 else ""))
    if not objective and obj_lines:
        objective = _plain(" ".join(obj_lines))
    return {"title": title, "status": status, "objective": objective[:600], "reqs": reqs, "diagrams": diagrams}


_DATES: Dict[Tuple[str, str], Dict[str, str]] = {}


def _git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=30, encoding="utf-8",
                             errors="replace")
        return out.stdout if out.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _changed(root: Path) -> Dict[str, str]:
    """Folder -> date of the newest commit touching it; one git call per HEAD, cached."""
    head = _git(root, "rev-parse", "HEAD").strip()
    key = (str(root), head)
    if key in _DATES:
        return _DATES[key]
    out: Dict[str, str] = {}
    current = ""
    for line in _git(root, "log", "--date=short", "--format=\x01%ad", "--name-only", "--", "specs", "prds").splitlines():
        if line.startswith("\x01"):
            current = line[1:].strip()
        elif line.strip():
            parts = line.strip().split("/")
            if len(parts) >= 3:
                out.setdefault("/".join(parts[:2]), current)
    if head:
        if len(_DATES) > 32:
            _DATES.clear()
        _DATES[key] = out
    return out


def _item(project: Project, path: Path, dates: Dict[str, str], today: date) -> Tuple[SpecItem, Dict]:
    rel = path.relative_to(project.root).as_posix()
    folder = rel.rsplit("/", 1)[0]
    try:
        parsed = _parse(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        parsed = {"title": "", "status": "", "objective": "", "reqs": [], "diagrams": []}
    changed = dates.get(folder) or datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
    try:
        days = (today - date.fromisoformat(changed)).days
    except ValueError:
        days = None
    ln = lane(parsed["status"])
    reqs = parsed["reqs"]
    m = re.match(r"^(\d+)", folder.split("/")[-1])
    item = SpecItem(folder=folder, path=rel, number=m.group(1) if m else "", title=parsed["title"] or folder.split("/")[-1],
                    status=parsed["status"][:160], short=_short(parsed["status"]), lane=ln, changed=changed, days=days,
                    stalled=ln in OPEN_LANES and days is not None and days > ACTIVE_DAYS,
                    req_done=sum(r.state == "done" for r in reqs), req_part=sum(r.state == "part" for r in reqs),
                    req_total=len(reqs))
    return item, parsed


def spec_items(project: Project, today: Optional[date] = None) -> List[SpecItem]:
    """One entry per spec folder, newest change first."""
    today = today or date.today()
    dates = _changed(project.root)
    items = []
    for pattern in PATTERNS:
        for path in sorted(project.root.glob(pattern)):
            items.append(_item(project, path, dates, today)[0])
    return sorted(items, key=lambda i: i.changed, reverse=True)


def spec_page(project: Project, folder: str, today: Optional[date] = None) -> SpecPage:
    folder = folder.strip("/")
    for pattern in PATTERNS:
        for path in project.root.glob(pattern):
            if path.relative_to(project.root).as_posix().rsplit("/", 1)[0] == folder:
                item, parsed = _item(project, path, _changed(project.root), today or date.today())
                return SpecPage(item=item, objective=parsed["objective"], requirements=parsed["reqs"],
                                diagrams=parsed["diagrams"][:8])
    raise KeyError(folder)


def specs_router(registry: ProjectRegistry) -> APIRouter:
    router = APIRouter()

    def load(pid: str) -> Project:
        try:
            return registry.reload(pid)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DeskConfigError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/api/specs")
    def get_specs(project: str) -> Dict:
        return {"items": [i.model_dump() for i in spec_items(load(project))], "active_days": ACTIVE_DAYS}

    @router.get("/api/spec")
    def get_spec(project: str, folder: str) -> SpecPage:
        try:
            return spec_page(load(project), folder)
        except KeyError:
            raise HTTPException(status_code=404, detail="no such spec")

    return router
