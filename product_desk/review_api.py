"""Routes for code review on the desk (spec-002 R9-R12): read a spec's REVIEW.md findings, run
`/code-review`, record Accept / Waive / Fix, and mark a spec Implemented only when no High finding is open."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from product_desk.agent_session import SessionBusy
from product_desk.config import DeskConfigError
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.readers import STATUS
from product_desk.review import (
    COMMAND_FILE, REVIEW_FILE, Decision, Finding, ReviewError, apply_decision, blockers, decision_status,
    fix_prompt, mark_implemented, parse_findings, review_prompt, spec_dir_of,
)

logger = logging.getLogger(__name__)
OnWrite = Callable[[Project, Path], None]


class ReviewOut(BaseModel):
    spec: str                                          # spec folder, relative to the project
    spec_status: str
    review_path: str
    exists: bool
    has_command: bool                                  # the project has .claude/commands/code-review.md
    findings: List[Finding]
    blockers: List[str]                                # ids of open High findings
    can_implement: bool


class SpecRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project: str
    spec: str


class DecideIn(SpecRef):
    finding: str
    decision: Decision
    reason: str = ""


class SentOut(BaseModel):
    prompt: str = ""
    status: str = ""


def _rel(project: Project, path: Path) -> str:
    return path.relative_to(project.root.resolve()).as_posix()


def review_router(registry: ProjectRegistry, on_write: Optional[OnWrite] = None) -> APIRouter:
    """`GET /api/review`, `POST /api/review/run|decide|implemented`; the app includes this router."""
    router = APIRouter()

    def locate(pid: str, spec: str) -> tuple[Project, Path]:
        try:
            project = registry.reload(pid)
            return project, spec_dir_of(project.root, spec)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DeskConfigError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ReviewError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from exc

    def write(project: Project, path: Path, text: str) -> None:
        if on_write:
            on_write(project, path)                    # the watcher reports it as the desk's own edit
        path.write_text(text, encoding="utf-8", newline="")

    def state(project: Project, spec_dir: Path) -> ReviewOut:
        review = spec_dir / REVIEW_FILE
        findings = parse_findings(review.read_text(encoding="utf-8")) if review.is_file() else []
        open_high = [f.id for f in blockers(findings)]
        status = STATUS.search((spec_dir / "spec.md").read_text(encoding="utf-8"))
        return ReviewOut(spec=_rel(project, spec_dir), spec_status=status.group(1).strip() if status else "",
                         review_path=_rel(project, review), exists=review.is_file(),
                         has_command=(project.root / COMMAND_FILE).is_file(), findings=findings,
                         blockers=open_high, can_implement=review.is_file() and not open_high)

    async def send(pid: str, prompt: str) -> None:
        try:
            await registry.session_for(pid).send(prompt)
        except SessionBusy as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ProjectError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/api/review")
    def get_review(project: str, spec: str) -> ReviewOut:
        p, spec_dir = locate(project, spec)
        return state(p, spec_dir)

    @router.post("/api/review/run")
    async def run_review(body: SpecRef) -> SentOut:
        p, spec_dir = locate(body.project, body.spec)
        if not (p.root / COMMAND_FILE).is_file():
            raise HTTPException(status_code=400, detail=f"this project has no {COMMAND_FILE.as_posix()}; add one to run a code review")
        prompt = review_prompt(_rel(p, spec_dir))
        logger.info("code review: sending %r", prompt)
        await send(body.project, prompt)
        return SentOut(prompt=prompt)

    @router.post("/api/review/decide")
    async def decide(body: DecideIn) -> SentOut:
        p, spec_dir = locate(body.project, body.spec)
        review = spec_dir / REVIEW_FILE
        if not review.is_file():
            raise HTTPException(status_code=404, detail=f"{_rel(p, review)} does not exist yet; run Code review first")
        before = review.read_text(encoding="utf-8")
        try:
            status = decision_status(body.decision, body.reason)
            text, finding = apply_decision(before, body.finding, status)
        except ReviewError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
        # Written before the Fix turn starts, so the agent's own "Fixed ..." lands after it, not under it.
        write(p, review, text)
        prompt = ""
        if body.decision == "fix":
            prompt = fix_prompt(_rel(p, spec_dir), finding)
            try:
                await send(body.project, prompt)
            except HTTPException:
                write(p, review, before)               # the turn didn't start: leave REVIEW.md as it was
                raise
        logger.info("review %s: %s -> %s", _rel(p, spec_dir), body.finding, status)
        return SentOut(prompt=prompt, status=status)

    @router.post("/api/review/implemented")
    def implemented(body: SpecRef) -> ReviewOut:
        p, spec_dir = locate(body.project, body.spec)
        current = state(p, spec_dir)
        if not current.exists:
            raise HTTPException(status_code=409, detail="no REVIEW.md yet: run Code review before marking the spec Implemented")
        if current.blockers:
            raise HTTPException(status_code=409, detail="open High findings block Implemented: " + ", ".join(current.blockers)
                                + ". Fix or waive them first.")
        spec_md = spec_dir / "spec.md"
        try:
            write(p, spec_md, mark_implemented(spec_md.read_text(encoding="utf-8")))
        except ReviewError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
        return state(p, spec_dir)

    return router
