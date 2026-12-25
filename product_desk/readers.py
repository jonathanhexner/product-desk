"""Navigator readers: turn one project file (or glob) into navigator items (R3)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel

from product_desk.config import NavSource
from product_desk.prd_check import warning as prd_warning

LINK = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
HEADING = re.compile(r"^(#{2,3})\s+(.*\S)\s*$")
CHECKBOX = re.compile(r"^\s*[-*]\s+\[ \]\s+(.*\S)\s*$")
# "**Status:** X", "**Status**: X" and "Status: **X**" all occur; stop at a separator or a dash.
STATUS = re.compile(r"\**Status\**\s*:\s*\**\s*([^·|\n*(—]+)")
H1 = re.compile(r"^#\s+(.*\S)\s*$", re.M)
# A heading counts as closed when it says so in words or is struck through.
CLOSED = re.compile(r"\b(closed|fixed|resolved|done|wontfix)\b|~~|✅", re.I)


class ReaderError(ValueError):
    """A navigator source that can't be read, worded for the owner."""


class NavItem(BaseModel):
    label: str
    path: str = ""
    status: str = ""
    line: Optional[int] = None
    warning: str = ""                                 # spec_glob: missing PRD sections (spec-002 R13)


def safe_path(project_root: Path, relative: str) -> Path:
    """Resolve a config path, refusing anything outside the project folder."""
    root = project_root.resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise ReaderError(f"'{relative}' is outside the project folder")
    return target


def _rel(project_root: Path, path: Path) -> str:
    return path.resolve().relative_to(project_root.resolve()).as_posix()


def _link_target(project_root: Path, table_file: Path, href: str) -> str:
    """A table link, relative to the file holding the table (as Markdown reads it), as a project path."""
    href = href.strip().split("#")[0]
    if not href or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
        return href
    target = (project_root / href.lstrip("/")) if href.startswith("/") else (table_file.parent / href)
    try:
        return _rel(project_root, target)
    except ValueError:
        return href


def _read_file(project_root: Path, source: NavSource) -> tuple[Path, List[str]]:
    if not source.file:
        raise ReaderError(f"source '{source.title}': reader {source.reader} needs 'file'")
    path = safe_path(project_root, source.file)
    if not path.is_file():
        raise ReaderError(f"source '{source.title}': {source.file} not found")
    return path, path.read_text(encoding="utf-8").splitlines()


def _cells(line: str) -> List[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


class Reader:
    name = ""

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        raise NotImplementedError


class MdTableReader(Reader):
    """Rows of the first table under the heading named by `table`."""

    name = "md_table"

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        path, lines = _read_file(project_root, source)
        start = 0
        if source.table:
            want = source.table.strip().lower()
            heads = [i for i, l in enumerate(lines) if (m := HEADING.match(l)) and m.group(2).strip().lower() == want]
            if not heads:
                raise ReaderError(f"source '{source.title}': no heading '{source.table}' in {source.file}")
            start = heads[0] + 1
        rows = []
        for line in lines[start:]:
            if line.lstrip().startswith("|"):
                rows.append(line)
            elif rows or HEADING.match(line):
                break
        if len(rows) < 2:
            raise ReaderError(f"source '{source.title}': no table found in {source.file}")
        header = [h.lower() for h in _cells(rows[0])]
        status_col = header.index("status") if "status" in header else None
        items = []
        for row in rows[2:]:
            cells = _cells(row)
            link = LINK.search(row)
            text = [LINK.sub(r"\1", c) for c in cells[:2]]
            status = LINK.sub(r"\1", cells[status_col]) if status_col is not None and status_col < len(cells) else ""
            target = _link_target(project_root, path, link.group(2)) if link else _rel(project_root, path)
            items.append(NavItem(label=" ".join(t for t in text if t), path=target, status=status))
        return items


class CheckboxReader(Reader):
    """Open `- [ ]` items."""

    name = "checkboxes"

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        path, lines = _read_file(project_root, source)
        rel = _rel(project_root, path)
        return [
            NavItem(label=m.group(1), path=rel, line=i + 1)
            for i, line in enumerate(lines)
            if (m := CHECKBOX.match(line))
        ]


class MdHeadingsReader(Reader):
    """`##` / `###` headings; with `filter: open`, closed ones are left out."""

    name = "md_headings"

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        path, lines = _read_file(project_root, source)
        rel = _rel(project_root, path)
        items = []
        for i, line in enumerate(lines):
            m = HEADING.match(line)
            if not m:
                continue
            if source.filter == "open" and CLOSED.search(m.group(2)):
                continue
            items.append(NavItem(label=m.group(2), path=rel, line=i + 1))
        return items


class SpecGlobReader(Reader):
    """One item per spec file matched by `glob`, with its title, Status line and PRD-format warning."""

    name = "spec_glob"

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        pattern = source.glob or "specs/*/spec.md"
        safe_path(project_root, pattern.split("*")[0] or ".")
        items = []
        for path in sorted(project_root.glob(pattern)):
            text = path.read_text(encoding="utf-8")
            h1 = H1.search(text)
            status = STATUS.search(text)
            items.append(NavItem(
                label=h1.group(1) if h1 else path.parent.name,
                path=_rel(project_root, path),
                status=status.group(1).strip() if status else "",
                warning=prd_warning(text),
            ))
        return items


class RunsReader(Reader):
    """Persona pipeline runs (`.desk/runs/<run>/`), newest first: the request, and the run's status."""

    name = "runs"

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        pattern = source.glob or ".desk/runs/*/run.yaml"
        items = []
        for path in sorted(project_root.glob(pattern), reverse=True):
            page = path.parent / "index.html"
            if not page.is_file():
                continue
            request = ""
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("request:"):
                    request = line.split(":", 1)[1].strip().strip("'\"")
                    break
            status = ""
            state = path.parent / "state.json"
            if state.is_file():
                try:
                    status = json.loads(state.read_text(encoding="utf-8")).get("status", "")
                except ValueError:
                    status = "unreadable"
            items.append(NavItem(label=(request or path.parent.name)[:90], path=_rel(project_root, page), status=status))
        return items


class ViewsReader(Reader):
    """Architecture views from `arch/views.yaml` (spec-005): one item per view; a stale or unchecked view
    carries a warning. No views file means no items."""

    name = "views"

    def read(self, project_root: Path, source: NavSource) -> List[NavItem]:
        from product_desk.views import INDEX, ViewsError, ViewsIndex, stale_views
        rel = source.file or INDEX
        safe_path(project_root, rel)
        try:
            index = ViewsIndex.load(project_root, rel)
        except ViewsError as exc:
            raise ReaderError(str(exc)) from exc
        if index is None:
            return []
        try:
            state = stale_views(project_root, index)
        except Exception as exc:                          # no git: show the views without staleness
            state = {v.id: "" for v in index.views}
        return [NavItem(label=f"{v.title} · {v.kind}", path=v.file, warning=state.get(v.id, ""))
                for v in index.views]


READERS: Dict[str, Reader] = {r.name: r for r in (MdTableReader(), CheckboxReader(), MdHeadingsReader(), SpecGlobReader(), RunsReader(), ViewsReader())}
