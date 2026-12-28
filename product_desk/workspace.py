"""The owner's workspace (spec-009): what needs the owner, each project's timeline, persona opinions per feature,
notes on a feature, and the context a feature chat starts with.

Everything is read from files the agent already keeps (`.desk/status/<id>.json`, git) or files only the desk
writes (`.desk/opinions/<id>.json`, `.desk/notes/<id>.json`), so nothing here races the agent.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from product_desk.ask import AskTarget
from product_desk.config import DeskConfigError
from product_desk.personas import Persona, PersonaError, PersonaRegistry, PersonaService
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.specs_board import OPEN_LANES, SpecItem, spec_items
from product_desk.status import ID, FeatureStatus, NextStep, StatusError, StatusStore

__all__ = ["ask_kind", "notices", "timeline", "OpinionStore", "NoteStore", "feature_context", "workspace_router",
           "OpinionRunner"]

logger = logging.getLogger(__name__)

OPINIONS_DIR = ".desk/opinions"
NOTES_DIR = ".desk/notes"
INBOX = ".desk/inbox.md"
OPINION_CAP_USD = 2.00                 # one refresh, every persona, one after another
NOW_WORDS = ("", "now", "today", "asap")
PAST_DAYS = 14

_GUESS = [("merge", r"\bmerg"), ("try", r"\b(try|phone test|test it|on your phone)\b"),
          ("look", r"\b(look|review|screenshot|check the page)\b"), ("prd", r"\b(prd|spec)\b.*\b(approv|ok)|\bapprove the (prd|spec)"),
          ("stuck", r"\b(stuck|blocked|hint)\b"), ("decision", r"\b(decide|choose|pick|answer)\b")]


def ask_kind(step: NextStep) -> str:
    """What a "you" step asks: the agent's own `ask`, else a guess from the words."""
    if step.ask:
        return step.ask
    words = step.what.lower()
    return next((kind for kind, rx in _GUESS if re.search(rx, words)), "other")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20, encoding="utf-8")
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _features(project: Project) -> List[tuple[FeatureStatus, Dict[str, Any], str]]:
    """(status, answers, id) for every readable feature page of the project."""
    store = StatusStore(project.root, project.config.status_dir)
    out = []
    for fid in store.ids():
        try:
            s = store.load(fid)
            out.append((s, store.answered(fid, s), fid))
        except StatusError:
            continue
    return out


class Notice(BaseModel):
    project: str
    project_name: str
    feature: str = ""
    feature_title: str = ""
    kind: str                          # decision | look | try | merge | stuck | prd | approval | other
    title: str
    why: str = ""
    since: str = ""                    # spec-012: when it was asked (else the feature's last update)
    priority: int = 2                  # 1 = do first; chat approvals are 0


def notices(registry: ProjectRegistry) -> List[Notice]:
    """Everything waiting for the owner, across projects (spec-009 R2): open decisions, "you" steps due now,
    chat approvals."""
    out: List[Notice] = []
    for p in registry.all():
        try:
            p = registry.reload(p.id)
        except (ProjectError, DeskConfigError):
            continue
        waiting = registry.pending_count(p.id)
        if waiting:
            out.append(Notice(project=p.id, project_name=p.name, kind="approval", priority=0, since=_now(),
                              title=f"{waiting} chat request(s) wait for your OK", why="Claude paused until you answer."))
        for s, answers, fid in _features(p):
            for d in s.decisions:
                if d.id not in answers:
                    out.append(Notice(project=p.id, project_name=p.name, feature=fid, feature_title=s.title,
                                      kind="decision", title=d.question, why=d.why, since=d.asked or s.updated,
                                      priority=d.priority))
            for n in s.next:
                if n.who == "you" and n.when.strip().lower() in NOW_WORDS:
                    out.append(Notice(project=p.id, project_name=p.name, feature=fid, feature_title=s.title,
                                      kind=ask_kind(n), title=n.what, why=s.headline, since=n.asked or s.updated,
                                      priority=n.priority))
    # spec-012 R3: chat approvals, then what the agent marked "do first", then the oldest ask.
    return sorted(out, key=lambda n: (n.priority, n.since or "9999"))


class Upcoming(BaseModel):
    feature: str
    feature_title: str
    who: str
    what: str
    when: str = ""


class InFlight(BaseModel):
    feature: str
    title: str
    headline: str = ""
    now: str = ""
    step: Optional[int] = None
    steps_left: Optional[int] = None
    waiting: int = 0
    updated: str = ""


class PastItem(BaseModel):
    kind: str                          # commit | event | shot
    text: str
    feature: str = ""
    file: str = ""


class PastDay(BaseModel):
    date: str
    items: List[PastItem] = Field(default_factory=list)


class Timeline(BaseModel):
    project: str
    name: str
    needs_you: int = 0
    in_flight: List[InFlight] = Field(default_factory=list)
    upcoming: List[Upcoming] = Field(default_factory=list)
    past: List[PastDay] = Field(default_factory=list)
    lifecycle: List[str] = Field(default_factory=list)
    specs: List[SpecItem] = Field(default_factory=list)      # spec-012: open specs, newest change first
    last_change: str = ""                                    # spec-012: the newest commit in the project


def timeline(registry: ProjectRegistry, project: Project, days: int = PAST_DAYS) -> Timeline:
    """What is left (in flight + upcoming) and what happened, newest day first (spec-009 R1)."""
    steps = len(project.config.lifecycle)
    t = Timeline(project=project.id, name=project.name, lifecycle=project.config.lifecycle)
    t.needs_you = sum(1 for n in notices_for(registry, project))
    days_map: Dict[str, List[PastItem]] = OrderedDict()

    def add(date: str, item: PastItem) -> None:
        days_map.setdefault(date[:10], []).append(item)

    for s, answers, fid in _features(project):
        waiting = sum(1 for d in s.decisions if d.id not in answers)
        t.in_flight.append(InFlight(feature=fid, title=s.title, headline=s.headline, now=s.now, step=s.step,
                                    steps_left=(steps - s.step - 1) if s.step is not None else None,
                                    waiting=waiting, updated=s.updated))
        for n in s.next:
            if n.who == "you" and n.when.strip().lower() in NOW_WORDS:
                continue                                 # that one is a notice, not upcoming
            t.upcoming.append(Upcoming(feature=fid, feature_title=s.title, who=n.who, what=n.what, when=n.when))
        for e in s.history:
            add(e.at, PastItem(kind="event", text=e.what, feature=fid))
        for shot in s.shots:
            if shot.at:
                add(shot.at, PastItem(kind="shot", text=shot.caption, feature=fid, file=shot.file))
    log = _git(project.root, "log", f"--since={days}.days", "--date=short", "--format=%ad%x09%s")
    for line in log.splitlines():
        date, _, subject = line.partition("\t")
        add(date, PastItem(kind="commit", text=subject))
    t.past = [PastDay(date=d, items=items[:12]) for d, items in sorted(days_map.items(), reverse=True)]
    t.specs = [i for i in spec_items(project) if i.lane in OPEN_LANES]
    t.last_change = _git(project.root, "log", "-1", "--date=short", "--format=%ad")
    t.in_flight.sort(key=lambda f: f.updated, reverse=True)
    return t


def notices_for(registry: ProjectRegistry, project: Project) -> List[Notice]:
    return [n for n in notices(registry) if n.project == project.id]


class _JsonStore:
    def __init__(self, root: Path, folder: str) -> None:
        self.dir = root / folder

    def path(self, fid: str) -> Path:
        if not re.match(ID, fid):
            raise StatusError(f"'{fid}' is not a feature id")
        return self.dir / f"{fid}.json"

    def read(self, fid: str, empty: Any) -> Any:
        path = self.path(fid)
        try:
            return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else empty
        except (OSError, ValueError):
            return empty

    def write(self, fid: str, data: Any) -> Path:
        path = self.path(fid)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return path


class OpinionStore(_JsonStore):
    """`.desk/opinions/<id>.json`: {role: {label, verdict, summary, likes, concerns, questions, step, at}}."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, OPINIONS_DIR)

    def all(self, fid: str) -> Dict[str, Any]:
        return self.read(fid, {})

    def put(self, fid: str, role: str, opinion: Dict[str, Any]) -> Path:
        data = self.all(fid)
        data[role] = opinion
        return self.write(fid, data)

    def stale(self, fid: str, step: Optional[int], roles: List[str]) -> bool:
        """Not written yet for this stage by every persona."""
        data = self.all(fid)
        return any(data.get(r, {}).get("step", "none") != step for r in roles)


class NoteIn(BaseModel):
    project: str
    text: str = Field(min_length=1, max_length=4000)
    about: str = Field(default="", max_length=80)        # the tab the note was written on: summary, mock, flow…


class NoteStore(_JsonStore):
    """`.desk/notes/<id>.json` (a list) and one line in `.desk/inbox.md`, so the agent picks it up."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, NOTES_DIR)
        self.root = root

    def all(self, fid: str) -> List[Dict[str, Any]]:
        return self.read(fid, [])

    def add(self, fid: str, text: str, about: str = "") -> List[Path]:
        text = " ".join(text.split())
        notes = self.all(fid)
        notes.append({"text": text, "about": about, "at": _now()})
        paths = [self.write(fid, notes)]
        inbox = self.root / INBOX
        new = not inbox.is_file()
        inbox.parent.mkdir(parents=True, exist_ok=True)
        with inbox.open("a", encoding="utf-8") as f:
            if new:
                f.write("# Requests from the owner (voice and phone)\n\nClaude: pick these up, then tick them.\n\n")
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            f.write(f"- [ ] {stamp} (note on {fid}{' · ' + about if about else ''}) {text}\n")
        paths.append(inbox)
        return paths


def feature_context(project: Project, fid: str) -> str:
    """The first lines of a chat message sent from a feature page (spec-009 R8): which papers to read."""
    store = StatusStore(project.root, project.config.status_dir)
    s = store.load(fid)
    papers = feature_papers(project, s, fid)
    views = "; ".join(f"{v['kind']} {v['file']}" for v in papers["views"]) or "none listed"
    return (f"[This message is about feature {fid} \"{s.title}\". PRD: {papers['prd'] or 'not found'}. "
            f"Status: {project.config.status_dir}/{fid}.json. Views: {views}. "
            f"Persona opinions: {OPINIONS_DIR}/{fid}.json. Owner's notes: {NOTES_DIR}/{fid}.json. "
            "Read what you need. If the owner asks for a change to the PRD, a view or a mock, show the change "
            "and ask before editing; then update the status file.]\n\n")


_VIEW_KIND = {"class": "classes", "modules": "classes", "deps": "classes", "prd": "other", "pipeline": "flow",
              "results": "other", "delta": "other", "deploy": "system", "adr": "other"}


def _number(fid: str) -> str:
    m = re.match(r"^(\d+)", fid)
    return m.group(1) if m else ""


def feature_papers(project: Project, s: FeatureStatus, fid: str) -> Dict[str, Any]:
    """The feature's PRD and views (spec-009 R6). What the status file names wins; otherwise the PRD is found by
    the feature's number (prds/<n>*/prd.md, specs/<n>*/spec.md), the views by `features:` in arch/views.yaml,
    and the project's system and subsystem views are always offered, so every feature shows where it sits."""
    from product_desk.views import INDEX, ViewsError, ViewsIndex
    prd = s.prd
    if not prd:
        num = _number(fid) or fid
        for pattern in (f"prds/{num}*/prd.md", f"prds/{fid}*.md", f"specs/{num}*/spec.md", f"specs/{fid}*/spec.md"):
            hits = sorted(project.root.glob(pattern))
            if hits:
                prd = hits[0].relative_to(project.root).as_posix()
                break
    views = [v.model_dump() for v in s.views]
    have = {v["file"] for v in views}
    try:
        index = ViewsIndex.load(project.root) if (project.root / INDEX).is_file() else None
    except (ViewsError, OSError, ValueError):
        index = None
    if index is not None:
        num = _number(fid)
        mine = [v for v in index.views if any(f == fid or (num and _number(f) == num) for f in v.features)]
        shared = [v for v in index.views if v.kind in ("system", "subsystem") and v not in mine]
        for v, new in [(v, True) for v in mine] + [(v, False) for v in shared]:
            if v.file in have or v.kind == "prd":
                continue
            have.add(v.file)
            views.append({"kind": _VIEW_KIND.get(v.kind, v.kind), "title": v.title, "file": v.file, "new": new,
                          "highlight": [], "project_view": not new})
    return {"prd": prd, "views": views}


_SECTION = {"problem": r"purpose|problem|why|objective|goal|summary",
            "background": r"background|context|how it works|what we know",
            "product": r"user impact|impact|what users see",
            "risks": r"risks?|what could go wrong"}


def _plain_md(text: str) -> str:
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]*)\*\*|__([^_]*)__", lambda m: m.group(1) or m.group(2), text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(text.split())


def prd_sections(text: str) -> Dict[str, Dict[str, Any]]:
    """The first paragraph and up to three bullets under each heading the brief can use."""
    out: Dict[str, Dict[str, Any]] = {}
    current, para, bullets = None, [], []

    def close() -> None:
        if current and current not in out and (para or bullets):
            out[current] = {"text": _plain_md(" ".join(para)), "bullets": [_plain_md(b) for b in bullets[:3]]}

    fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence or line.lstrip().startswith("<!--"):
            continue
        h = re.match(r"^#{2,4}\s+(.*)", line)
        if h:
            close()
            title = h.group(1).strip().lower()
            current = next((k for k, rx in _SECTION.items() if re.search(rx, title)), None)
            para, bullets = [], []
            continue
        if current is None:
            continue
        b = re.match(r"^\s*(?:[-*]|\d+[.)])\s+(.*)", line)
        if b:
            bullets.append(b.group(1))
        elif bullets and line.startswith((" ", "	")) and line.strip():
            bullets[-1] += " " + line.strip()          # a bullet wrapped onto the next line
        elif line.strip() and not bullets and not line.startswith(("|", "```", ">")):
            para.append(line.strip())
    close()
    return out


def feature_brief(project: Project, s: FeatureStatus, papers: Dict[str, Any]) -> Dict[str, Any]:
    """The decision brief (spec-009 R11): what the status file says, filled from the PRD where it is silent."""
    brief = s.brief.model_dump() if s.brief else {"ask": "", "problem": "", "background": [], "context": [],
                                                   "numbers": [], "impact": {"product": "", "engineering": "", "business": ""},
                                                   "risks": [], "key_view": ""}
    filled: List[str] = []
    prd = papers.get("prd") or ""
    sections: Dict[str, Dict[str, Any]] = {}
    if prd and (project.root / prd).is_file():
        try:
            sections = prd_sections((project.root / prd).read_text(encoding="utf-8"))
        except OSError:
            sections = {}
    if not brief["problem"] and "problem" in sections:
        brief["problem"] = sections["problem"]["text"] or "; ".join(sections["problem"]["bullets"])
        filled.append("problem")
    if not brief["background"] and "background" in sections:
        bg = sections["background"]
        brief["background"] = bg["bullets"] or ([bg["text"]] if bg["text"] else [])
        filled.append("background")
    if not brief["impact"]["product"] and "product" in sections:
        brief["impact"]["product"] = sections["product"]["text"] or "; ".join(sections["product"]["bullets"])
        filled.append("impact")
    if not brief["risks"] and "risks" in sections:
        brief["risks"] = sections["risks"]["bullets"] or [sections["risks"]["text"]]
        filled.append("risks")
    if not brief["context"]:
        refs = [{"label": "PRD", "file": prd, "href": ""}] if prd else []
        refs += [{"label": v["title"], "file": v["file"], "href": ""} for v in papers["views"]
                 if v.get("file") and v["kind"] in ("system", "subsystem")][:5]
        brief["context"] = refs
    if not brief["key_view"]:
        own = [v for v in papers["views"] if v.get("file") and v.get("new")]
        system = [v for v in papers["views"] if v.get("file") and v["kind"] == "system"]
        brief["key_view"] = (own or system or [{"file": ""}])[0]["file"]
    brief["filled_from_prd"] = filled
    return brief


def opinion_question(s: FeatureStatus, lifecycle: List[str]) -> str:
    stage = lifecycle[s.step] if s.step is not None and s.step < len(lifecycle) else "not set"
    views = ", ".join(v.file for v in s.views)
    return (f"Give your opinion, from your role, of the feature \"{s.title}\" at its current stage ({stage}). "
            f"Where it stands: {s.headline} {s.now} "
            + (f"Its views: {views}. " if views else "")
            + "Say what it means from where you sit, what you like, your concerns with a fix each, and questions. "
              "Start with a one-line summary.")


Emit = Callable[[Dict[str, Any]], Awaitable[None]]


class OpinionRunner:
    """Personas write their opinion of a feature by themselves when its stage changes (spec-009 R4, R5)."""

    def __init__(self, registry: ProjectRegistry, emit_for: Callable[[Project], Emit],
                 mark_own: Callable[[Project], Callable[[Path], None]], service_factory=None) -> None:
        self.registry = registry
        self.emit_for = emit_for
        self.mark_own = mark_own
        self.service_factory = service_factory
        self.services: Dict[str, PersonaService] = {}
        self.queue: List[tuple[str, str]] = []

    def _service(self, project: Project, emit: Emit) -> PersonaService:
        if self.service_factory:
            return self.service_factory(project, emit)
        from product_desk.claude_cli import resolve as resolve_cli
        cli_path, _ = resolve_cli(self.registry.prefs.cli)
        return PersonaService(project.root, emit, cli_path=cli_path, cost_cap_usd=OPINION_CAP_USD)

    def personas(self, project: Project) -> List[Persona]:
        try:
            return PersonaRegistry(project.root).load(project.config)
        except PersonaError as exc:
            logger.warning("opinions: %s", exc)
            return []

    def due(self, project: Project) -> List[str]:
        """Features whose opinions are older than their stage."""
        if project.config.opinions != "auto":
            return []
        roles = [p.role for p in self.personas(project)]
        store = OpinionStore(project.root)
        return [fid for s, _, fid in _features(project) if roles and store.stale(fid, s.step, roles)]

    async def refresh(self, project: Project, fid: str) -> Dict[str, Any]:
        """Ask every persona about one feature; each answer is saved as it arrives."""
        status = StatusStore(project.root, project.config.status_dir).load(fid)
        personas = self.personas(project)
        if not personas:
            return {"skipped": "no personas"}
        store = OpinionStore(project.root)
        project_emit = self.emit_for(project)
        mark = self.mark_own(project)

        async def emit(event: Dict[str, Any]) -> None:
            if event.get("type") == "persona_answer" and event.get("status") == "answered" and event.get("text"):
                opinion = {k: event.get(k) for k in ("label", "verdict", "why", "likes", "concerns", "questions")}
                opinion.update(step=status.step, at=_now())
                mark(store.path(fid))
                store.put(fid, event["role"], opinion)
                await project_emit({"type": "opinion", "feature": fid, "role": event["role"]})

        target_file = status.prd if status.prd and (project.root / status.prd).is_file() \
            else f"{project.config.status_dir}/{fid}.json"
        service = self._service(project, emit)
        return await service.run(personas, AskTarget(file=target_file), opinion_question(status, project.config.lifecycle),
                                 f"opinions-{fid}", about=status.title)

    async def tick(self) -> None:
        """One pass over every project: refresh the first due feature (one at a time keeps cost and load low)."""
        for p in self.registry.all():
            try:
                p = self.registry.reload(p.id)
                for fid in self.due(p):
                    logger.info("opinions: refreshing %s / %s", p.name, fid)
                    await self.refresh(p, fid)
                    return
            except (ProjectError, DeskConfigError, StatusError) as exc:
                logger.warning("opinions: %s", exc)

    async def loop(self, every_s: float = 120.0) -> None:
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception as exc:                     # never let one bad run stop the loop
                logger.warning("opinions loop: %s", exc)
            await asyncio.sleep(every_s)


def workspace_router(registry: ProjectRegistry, mark_own: Callable[[Project], Callable[[Path], None]],
                     runner: Optional[OpinionRunner] = None) -> APIRouter:
    router = APIRouter()

    def load(pid: str) -> Project:
        try:
            return registry.reload(pid)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DeskConfigError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/api/notices")
    def get_notices() -> Dict[str, Any]:
        return {"notices": [n.model_dump() for n in notices(registry)]}

    @router.get("/api/timeline")
    def get_timeline(project: str) -> Timeline:
        return timeline(registry, load(project))

    @router.get("/api/feature/{fid}")
    def get_papers(fid: str, project: str) -> Dict[str, Any]:
        p = load(project)
        try:
            status = StatusStore(p.root, p.config.status_dir).load(fid)
            papers = feature_papers(p, status, fid)
            papers["brief"] = feature_brief(p, status, papers)
            return papers
        except StatusError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.get("/api/opinions/{fid}")
    def get_opinions(fid: str, project: str) -> Dict[str, Any]:
        p = load(project)
        try:
            roles = [{"role": x.role, "label": x.label} for x in PersonaRegistry(p.root).load(p.config)]
        except PersonaError:
            roles = []
        try:
            return {"opinions": OpinionStore(p.root).all(fid), "personas": roles}
        except StatusError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/opinions/{fid}/refresh")
    async def refresh_opinions(fid: str, body: Dict[str, str]) -> Dict[str, Any]:
        p = load(body.get("project", ""))
        if runner is None:
            raise HTTPException(status_code=503, detail="opinions are off")
        try:
            StatusStore(p.root, p.config.status_dir).load(fid)
        except StatusError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        asyncio.get_running_loop().create_task(runner.refresh(p, fid))
        return {"started": True}

    @router.get("/api/notes/{fid}")
    def get_notes(fid: str, project: str) -> Dict[str, Any]:
        try:
            return {"notes": NoteStore(load(project).root).all(fid)}
        except StatusError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/notes/{fid}")
    def post_note(fid: str, body: NoteIn) -> Dict[str, Any]:
        p = load(body.project)
        store = NoteStore(p.root)
        try:
            for path in (store.path(fid), p.root / INBOX):
                mark_own(p)(path)
            store.add(fid, body.text, body.about)
        except StatusError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"notes": store.all(fid)}

    return router
