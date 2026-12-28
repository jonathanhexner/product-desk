"""Feature pages (spec-005): one status file per feature, kept by Claude; the owner's answers kept by the desk.

`<status_dir>/<id>.json` is written by the agent (headline, stages, next steps, decisions, details).
`<status_dir>/<id>.answers.json` is written only by the desk when the owner taps an option, so the two never race.
The agent reads the answers file on its next turn.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from product_desk.config import DeskConfigError
from product_desk.projects import Project, ProjectError, ProjectRegistry

__all__ = ["FeatureStatus", "StatusStore", "StatusError", "status_router"]

logger = logging.getLogger(__name__)

ID = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
ANSWERS = ".answers.json"
State = Literal["done", "now", "todo", "warn", "parked"]


class StatusError(ValueError):
    """A status-file problem, worded for the owner."""


class Stage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    label: str
    state: State = "todo"
    note: str = ""


# What a "you" step asks of the owner (spec-009 R2); left empty, the desk guesses from the words.
Ask = Literal["", "decision", "look", "try", "merge", "stuck", "prd", "other"]


class NextStep(BaseModel):
    model_config = ConfigDict(extra="ignore")
    who: Literal["you", "claude", "other"] = "claude"
    what: str
    when: str = ""
    ask: Ask = ""
    asked: str = ""                            # spec-012: when the owner was first asked (ISO date)
    priority: int = Field(default=2, ge=1, le=3)   # spec-012: 1 = do first, 3 = whenever

    @field_validator("priority", mode="before")
    @classmethod
    def _priority_in_range(cls, value: Any) -> Any:
        return _priority(value)


def _priority(value: Any) -> int:
    """An odd priority becomes the nearest valid one, so one typo never hides the whole feature page."""
    try:
        return min(3, max(1, int(value)))
    except (TypeError, ValueError):
        return 2


class Option(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(pattern=ID)
    label: str
    detail: str = ""
    recommended: bool = False
    implications: List[str] = Field(default_factory=list)  # spec-009 R11: what follows if the owner picks it


class Decision(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(pattern=ID)
    question: str
    why: str = ""
    options: List[Option] = Field(default_factory=list)
    allow_other: bool = True
    answer: str = ""                           # spec-012: the owner answered elsewhere (chat, voice); closes it
    asked: str = ""
    priority: int = Field(default=2, ge=1, le=3)

    @field_validator("priority", mode="before")
    @classmethod
    def _priority_in_range(cls, value: Any) -> Any:
        return _priority(value)


class Item(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str
    state: State = "todo"


class Detail(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str
    summary: str = ""
    state: State = "todo"
    items: List[Item] = Field(default_factory=list)


class Link(BaseModel):
    model_config = ConfigDict(extra="ignore")
    label: str
    href: str


ViewKind = Literal["mock", "system", "subsystem", "flow", "sequence", "classes", "tests", "state", "data",
                   "contract", "other"]


class FeatureView(BaseModel):
    """One view of a feature (spec-009 R6): a diagram of its own (`new`), or a project view with its parts marked."""
    model_config = ConfigDict(extra="ignore")
    kind: ViewKind = "other"
    title: str = Field(default="", validation_alias=AliasChoices("title", "label"))
    file: str = ""                                          # a project file, drawn in the tab
    href: str = ""                                          # or a page elsewhere (a guide artifact), opened in a new tab
    new: bool = True
    highlight: List[str] = Field(default_factory=list)     # labels in a project view this feature changes


    @model_validator(mode="after")
    def _somewhere(self) -> "FeatureView":
        if re.match(r"^https?://", self.file):              # a web page given as `file`: open it, don't embed it
            self.href, self.file = self.href or self.file, ""
        if not self.file and not self.href:
            raise ValueError("a view needs file or href")
        return self


class Shot(BaseModel):
    model_config = ConfigDict(extra="ignore")
    file: str
    caption: str = ""
    at: str = ""


class Event(BaseModel):
    """Something that happened to the feature, for the project timeline (spec-009 R1)."""
    model_config = ConfigDict(extra="ignore")
    at: str
    what: str


class Ref(BaseModel):
    model_config = ConfigDict(extra="ignore")
    label: str
    file: str = ""
    href: str = ""


class Number(BaseModel):
    model_config = ConfigDict(extra="ignore")
    label: str
    value: str
    note: str = ""


class Impact(BaseModel):
    model_config = ConfigDict(extra="ignore")
    product: str = ""
    engineering: str = ""
    business: str = ""


class Brief(BaseModel):
    """The decision brief on top of the feature page (spec-009 R11): what a CEO or head of engineering reads first."""
    model_config = ConfigDict(extra="ignore")
    ask: str = ""                              # one line: what the owner is asked to decide or approve
    problem: str = ""                          # one or two sentences
    background: List[str] = Field(default_factory=list)      # at most three bullets
    context: List[Ref] = Field(default_factory=list)         # architecture docs to click into
    numbers: List[Number] = Field(default_factory=list)      # the few numbers the decision rests on
    impact: Impact = Field(default_factory=Impact)
    risks: List[str] = Field(default_factory=list)
    key_view: str = ""                         # the one chart to show large (a file of `views`)


class FeatureStatus(BaseModel):
    """The contract the agent writes (schema version 1)."""

    model_config = ConfigDict(extra="ignore")
    id: str = Field(default="", pattern=r"^$|" + ID)
    title: str
    headline: str = ""
    updated: str = ""
    step: Optional[int] = None                 # index into desk.yaml `lifecycle`; earlier steps count as done
    stages: List[Stage] = Field(default_factory=list)
    now: str = ""
    next: List[NextStep] = Field(default_factory=list)
    decisions: List[Decision] = Field(default_factory=list)
    details: List[Detail] = Field(default_factory=list)
    links: List[Link] = Field(default_factory=list)
    prd: str = ""                              # spec-009: the PRD file, project-relative
    brief: Optional[Brief] = None
    views: List[FeatureView] = Field(default_factory=list)

    @field_validator("brief", mode="before")
    @classmethod
    def _brief_or_none(cls, value: Any) -> Any:
        try:
            return Brief.model_validate(value) if value else None
        except ValidationError:
            logger.info("feature page: dropped a bad brief")
            return None

    @field_validator("views", "shots", "history", mode="before")
    @classmethod
    def _skip_bad(cls, items: Any, info: Any) -> Any:
        """One malformed view, shot or event is dropped, not the whole page."""
        model = {"views": FeatureView, "shots": Shot, "history": Event}[info.field_name]
        good = []
        for item in items or []:
            try:
                model.model_validate(item)
                good.append(item)
            except ValidationError:
                logger.info("feature page: dropped a bad %s entry", info.field_name)
        return good
    shots: List[Shot] = Field(default_factory=list)
    history: List[Event] = Field(default_factory=list)


class Answer(BaseModel):
    choice: str = Field(max_length=2000)       # an option id, or free text when the decision allows "other"
    note: str = Field(default="", max_length=4000)
    at: str = ""


class AnswerIn(BaseModel):
    project: str
    decision: str = Field(pattern=ID)
    choice: str = Field(min_length=1, max_length=2000)
    note: str = Field(default="", max_length=4000)


class StatusStore:
    """Reads the status files under one project's `status_dir`; writes only answers files."""

    def __init__(self, root: Path, status_dir: str) -> None:
        self.root = root.resolve()
        self.dir = (self.root / status_dir).resolve()
        if self.dir != self.root and self.root not in self.dir.parents:
            raise StatusError(f"status_dir '{status_dir}' is outside the project")

    def ids(self) -> List[str]:
        if not self.dir.is_dir():
            return []
        return sorted(p.stem for p in self.dir.glob("*.json")
                      if not p.name.endswith(ANSWERS) and re.match(ID, p.stem))

    def _path(self, fid: str, suffix: str = ".json") -> Path:
        if not re.match(ID, fid):
            raise StatusError(f"'{fid}' is not a feature id")
        return self.dir / (fid + suffix)

    def load(self, fid: str) -> FeatureStatus:
        path = self._path(fid)
        if not path.is_file():
            raise StatusError(f"no status file for '{fid}'")
        try:
            status = FeatureStatus.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError as exc:
            raise StatusError(f"{path.name}: not valid JSON (line {exc.lineno})") from exc
        except ValidationError as exc:
            first = exc.errors()[0]
            raise StatusError(f"{path.name}: key '{'.'.join(map(str, first['loc']))}': {first['msg']}") from exc
        return status.model_copy(update={"id": fid})

    def answers(self, fid: str) -> Dict[str, Answer]:
        path = self._path(fid, ANSWERS)
        if not path.is_file():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return {k: Answer.model_validate(v) for k, v in raw.items()}
        except (json.JSONDecodeError, ValidationError, AttributeError):
            logger.warning("%s unreadable; showing no answers", path)
            return {}

    def answered(self, fid: str, status: Optional[FeatureStatus] = None) -> Dict[str, Answer]:
        """The owner's taps plus answers the agent recorded in the status file (spec-012 R1: answered in chat)."""
        out = dict(self.answers(fid))
        s = status or self.load(fid)
        for d in s.decisions:
            if d.answer and d.id not in out:
                out[d.id] = Answer(choice=d.answer[:2000], note="answered outside the desk", at=d.asked or s.updated)
        return out

    def answer(self, fid: str, decision: str, choice: str, note: str) -> Path:
        status = self.load(fid)
        found = next((d for d in status.decisions if d.id == decision), None)
        if found is None:
            raise StatusError(f"'{fid}' has no decision '{decision}'")
        if not found.allow_other and choice not in {o.id for o in found.options}:
            raise StatusError(f"'{choice}' is not one of the options")
        current = self.answers(fid)
        current[decision] = Answer(choice=choice, note=note, at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        path = self._path(fid, ANSWERS)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: v.model_dump() for k, v in current.items()}, indent=2, ensure_ascii=False),
                       encoding="utf-8")
        tmp.replace(path)
        return path


class FeatureSummary(BaseModel):
    id: str
    title: str
    headline: str
    updated: str
    step: Optional[int]
    waiting: int                               # decisions with no answer yet
    error: str = ""


class StatusList(BaseModel):
    features: List[FeatureSummary]
    lifecycle: List[str]


class FeaturePage(BaseModel):
    status: FeatureStatus
    answers: Dict[str, Answer]
    lifecycle: List[str]


def status_router(registry: ProjectRegistry, mark_own: Callable[[Project], Callable[[Path], None]]) -> APIRouter:
    """`GET /api/status`, `GET /api/status/{id}`, `POST /api/status/{id}/answer`; the app includes this router."""
    router = APIRouter()

    def store_for(pid: str) -> tuple[Project, StatusStore]:
        try:
            project = registry.reload(pid)
            return project, StatusStore(project.root, project.config.status_dir)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (DeskConfigError, StatusError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/api/status")
    def list_status(project: str) -> StatusList:
        proj, store = store_for(project)
        out = []
        for fid in store.ids():
            try:
                s = store.load(fid)
            except StatusError as exc:
                out.append(FeatureSummary(id=fid, title=fid, headline="", updated="", step=None, waiting=0, error=str(exc)))
                continue
            answered = store.answered(fid, s)
            out.append(FeatureSummary(id=fid, title=s.title, headline=s.headline, updated=s.updated, step=s.step,
                                      waiting=sum(1 for d in s.decisions if d.id not in answered)))
        return StatusList(features=sorted(out, key=lambda f: f.updated, reverse=True), lifecycle=proj.config.lifecycle)

    @router.get("/api/status/{fid}")
    def get_status(fid: str, project: str) -> FeaturePage:
        proj, store = store_for(project)
        try:
            s = store.load(fid)
            return FeaturePage(status=s, answers=store.answered(fid, s), lifecycle=proj.config.lifecycle)
        except StatusError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/status/{fid}/answer")
    def post_answer(fid: str, body: AnswerIn) -> Dict[str, Answer]:
        proj, store = store_for(body.project)
        try:
            path = store._path(fid, ANSWERS)
            mark_own(proj)(path)
            store.answer(fid, body.decision, body.choice, body.note)
        except StatusError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        logger.info("answer saved: %s %s", fid, body.decision)
        return store.answers(fid)

    return router
