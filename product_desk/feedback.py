"""Like / Dislike / Question on document sections, kept in a `feedback.md` next to the document (spec-002 R5-R8).

The file is plain markdown, one `###` block per entry, so it diffs cleanly in git and the agent can read it.
New entries go at the end; the owner can remove one of theirs from the page (git keeps the history).
"""

from __future__ import annotations

import logging
import re
import secrets
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, field_validator

from product_desk.ask import _plain
from product_desk.documents import DocumentError, DocumentService
from product_desk.projects import Project, ProjectError, ProjectRegistry

logger = logging.getLogger(__name__)

FEEDBACK_NAME = "feedback.md"
BRIDGE = Path(__file__).parent / "static" / "feedback_bridge.js"
Kind = Literal["like", "dislike", "question"]
MAX_NOTE = 500                                         # characters of the optional note
MAX_FIELD = 120                                        # heading, anchor
HEADER = (
    "# Feedback\n\n"
    "Owner feedback from product-desk on the documents in this folder: Like / Dislike / Question per section.\n"
    "One `###` block per entry, newest last. Agent: read this before revising these documents; when you act on\n"
    "an entry, change its `Status: open` line to `Status: done - <what changed>`.\n"
)
ENTRY = re.compile(r"^### (fb-[0-9a-f]{8}) \| ([^|]*?) \| (like|dislike|question) \| (.*?)\s*$")
_LOCK = threading.Lock()                               # one writer at a time per desk process


class FeedbackError(ValueError):
    """Feedback that can't be saved or removed, worded for the owner."""


class FeedbackEntry(BaseModel):
    id: str
    date: str                                          # "YYYY-MM-DD HH:MM", local time
    kind: Kind
    target: str                                        # project-relative "file#anchor"
    heading: str = ""                                  # the section's heading text
    text: str = ""                                     # the owner's note, may be empty
    answer: str = ""                                   # a persona's answer to a question (R7)
    status: str = "open"                               # "open", or "done - <what changed>"

    @property
    def file(self) -> str:
        return self.target.split("#", 1)[0]

    @property
    def anchor(self) -> str:
        return self.target.split("#", 1)[1] if "#" in self.target else ""

    def to_markdown(self) -> str:
        lines = [f"### {self.id} | {self.date} | {self.kind} | {self.target}"]
        if self.heading:
            lines.append(f"Section: {self.heading}")
        lines += ["> " + line for line in self.text.split("\n")] if self.text else []
        if self.answer:
            lines.append(f"Answer: {self.answer}")
        lines.append(f"Status: {self.status}")
        return "\n".join(lines) + "\n"


def _one_line(value: str, limit: int) -> str:
    return _plain(value, limit).replace("|", "/")


def _parse(lines: List[str]) -> Optional[FeedbackEntry]:
    m = ENTRY.match(lines[0])
    if not m:
        return None
    entry = FeedbackEntry(id=m.group(1), date=m.group(2).strip(), kind=m.group(3), target=m.group(4))
    quoted: List[str] = []
    for line in lines[1:]:
        if line.startswith("Section: "):
            entry.heading = line[len("Section: "):].strip()
        elif line.startswith(">"):
            quoted.append(line[2:] if line.startswith("> ") else line[1:])
        elif line.startswith("Answer: "):
            entry.answer = line[len("Answer: "):].strip()
        elif line.startswith("Status: "):
            entry.status = line[len("Status: "):].strip() or "open"
    entry.text = "\n".join(quoted).strip()
    return entry


def _blocks(text: str) -> List[List[str]]:
    """The file's lines grouped: the part before the first `###`, then one group per `###` block."""
    groups: List[List[str]] = [[]]
    for line in text.splitlines():
        if line.startswith("### "):
            groups.append([])
        groups[-1].append(line)
    return groups


class FeedbackStore:
    """The feedback.md of one folder (a spec dir, or wherever the document lives)."""

    def __init__(self, folder: Path, on_write: Callable[[Path], None] = lambda _p: None) -> None:
        self.path = folder / FEEDBACK_NAME
        self.on_write = on_write

    def _read(self) -> str:
        return self.path.read_text(encoding="utf-8") if self.path.is_file() else ""

    def _write(self, text: str) -> None:
        self.on_write(self.path)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8", newline="\n")
        tmp.replace(self.path)

    def entries(self) -> List[FeedbackEntry]:
        out = []
        for group in _blocks(self._read())[1:]:
            entry = _parse(group)
            if entry is not None:
                out.append(entry)
        return out

    def open_questions(self) -> List[FeedbackEntry]:
        return [e for e in self.entries() if e.kind == "question" and e.status.lower().startswith("open")]

    def append(self, kind: Kind, target: str, heading: str = "", text: str = "",
               now: Optional[datetime] = None) -> FeedbackEntry:
        entry = FeedbackEntry(id="fb-" + secrets.token_hex(4), date=(now or datetime.now()).strftime("%Y-%m-%d %H:%M"),
                              kind=kind, target=_one_line(target, 600), heading=_one_line(heading, MAX_FIELD),
                              text=_plain(text, MAX_NOTE, keep_lines=True))
        with _LOCK:
            old = self._read()
            if not old.strip():
                old = HEADER
            self._write(old.rstrip("\n") + "\n\n" + entry.to_markdown())
        logger.info("feedback %s %s on %s", entry.id, kind, entry.target)
        return entry

    def _replace(self, entry_id: str, change: Callable[[FeedbackEntry], Optional[FeedbackEntry]]) -> None:
        """Rewrite one block (or drop it when `change` returns None); every other line stays as it was."""
        with _LOCK:
            groups = _blocks(self._read())
            for i, group in enumerate(groups[1:], start=1):
                entry = _parse(group)
                if entry is not None and entry.id == entry_id:
                    new = change(entry)
                    tail = [line for line in group if not line.strip()][:1]           # keep one blank separator
                    groups[i] = (new.to_markdown().rstrip("\n").split("\n") + tail) if new else []
                    break
            else:
                raise FeedbackError(f"feedback {entry_id} not found in {self.path.name}")
            self._write("\n".join(line for g in groups for line in g).rstrip("\n") + "\n")

    def remove(self, entry_id: str) -> None:
        self._replace(entry_id, lambda _e: None)
        logger.info("feedback %s removed", entry_id)

    def add_answer(self, entry_id: str, who: str, answer: str) -> None:
        """A persona's answer under a question (R7); the persona button arrives with spec-002 W1."""
        def change(e: FeedbackEntry) -> FeedbackEntry:
            e.answer = f"({_one_line(who, MAX_FIELD)}) {_plain(answer, MAX_NOTE * 4)}"
            return e
        self._replace(entry_id, change)


def feedback_script() -> str:
    """The per-section controls that run inside the document frame; read each time like the Ask picker."""
    return BRIDGE.read_text(encoding="utf-8")


def revise_note(project_root: Path, shown: Path) -> str:
    """For an Edit turn: name the folder's feedback.md so the agent reads it and marks what it acted on (R8)."""
    path = shown.parent / FEEDBACK_NAME
    if not path.is_file():
        return ""
    rel = path.resolve().relative_to(project_root.resolve()).as_posix()
    return (f"\n\nOwner feedback on this folder is in {rel}: read it first. For entries you act on, "
            "change `Status: open` to `Status: done - <what changed>`.")


# --- Routes -------------------------------------------------------------------------------------

class FeedbackIn(BaseModel):
    """One Like / Dislike / Question from the page; every field is page input."""

    model_config = ConfigDict(extra="forbid")

    project: str
    path: str                                          # the shown file, project-relative
    kind: Kind
    anchor: str = ""
    heading: str = ""
    text: str = ""

    @field_validator("anchor", "heading", mode="before")
    @classmethod
    def _short(cls, v: object) -> str:
        return _one_line(str(v or ""), MAX_FIELD)

    @field_validator("text", mode="before")
    @classmethod
    def _note(cls, v: object) -> str:
        return _plain(str(v or ""), MAX_NOTE, keep_lines=True)


class FeedbackList(BaseModel):
    file: str                                          # project-relative feedback.md
    entries: List[FeedbackEntry]


def feedback_router(registry: ProjectRegistry,
                    mark_own: Callable[[Project], Callable[[Path], None]]) -> APIRouter:
    """`GET/POST /api/feedback`, `DELETE /api/feedback/{id}`; the app includes this router."""
    router = APIRouter()

    def locate(pid: str, rel: str) -> tuple[Project, Path, List[str]]:
        """The project, the shown file and the names entries use for it (the .md source first)."""
        try:
            project = registry.get(pid)
            shown = DocumentService(project.root, None, False).resolve(rel)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DocumentError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if shown.name.lower() in (FEEDBACK_NAME, "feedback.html"):
            raise HTTPException(status_code=400, detail="feedback.md itself takes no feedback")
        root = project.root.resolve()
        names = [shown.relative_to(root).as_posix()]
        md = shown.with_suffix(".md")
        if shown.suffix.lower() in (".html", ".htm") and md.is_file():
            names.insert(0, md.relative_to(root).as_posix())
        return project, shown, names

    def listing(project: Project, shown: Path, names: List[str]) -> FeedbackList:
        store = FeedbackStore(shown.parent)
        mine = [e for e in store.entries() if e.file in names]
        return FeedbackList(file=store.path.relative_to(project.root.resolve()).as_posix(), entries=mine)

    @router.get("/api/feedback")
    def list_feedback(project: str, path: str) -> FeedbackList:
        return listing(*locate(project, path))

    @router.post("/api/feedback")
    def add_feedback(body: FeedbackIn) -> FeedbackList:
        project, shown, names = locate(body.project, body.path)
        target = names[0] + (f"#{body.anchor}" if body.anchor else "")
        FeedbackStore(shown.parent, mark_own(project)).append(body.kind, target, body.heading, body.text)
        return listing(project, shown, names)

    @router.delete("/api/feedback/{entry_id}")
    def remove_feedback(entry_id: str, project: str, path: str) -> FeedbackList:
        p, shown, names = locate(project, path)
        store = FeedbackStore(shown.parent, mark_own(p))
        if not any(e.id == entry_id and e.file in names for e in store.entries()):
            raise HTTPException(status_code=404, detail=f"feedback {entry_id} not found for this document")
        try:
            store.remove(entry_id)
        except FeedbackError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return listing(p, shown, names)

    return router

