"""The owner's decisions for a run (gates approved, answers, overrides, the approved safety settings).

Kept outside the project, in ~/.product_desk/runs/<id>.json, and written only by the owner's commands
(`approve`, `answer`, `override`, `approve-plan`), so the runner (which writes state.json) and the AI editing
run.yaml never write it. One writer per file (self-review finding: state.json races)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def desk_home() -> Path:
    """~/.product_desk, or PRODUCT_DESK_HOME (tests)."""
    return Path(os.environ.get("PRODUCT_DESK_HOME") or (Path.home() / ".product_desk"))


def run_id(folder: Path) -> str:
    return hashlib.sha256(str(folder.resolve()).lower().encode("utf-8")).hexdigest()[:12]


class Answer(BaseModel):
    text: str
    reopen: List[str] = Field(default_factory=list)    # stages to ask again with this answer


class OwnerDecisions(BaseModel):
    folder: str = ""
    approved_gates: List[str] = Field(default_factory=list)
    overridden: List[str] = Field(default_factory=list)
    answers: List[Answer] = Field(default_factory=list)
    approved_safety: Optional[Dict[str, Any]] = None

    def answer_text(self) -> str:
        return "\n".join(a.text for a in self.answers)


def owner_path(folder: Path) -> Path:
    return desk_home() / "runs" / f"{run_id(folder)}.json"


def load(folder: Path) -> OwnerDecisions:
    path = owner_path(folder)
    if not path.is_file():
        return OwnerDecisions(folder=str(folder.resolve()))
    return OwnerDecisions(**json.loads(path.read_text(encoding="utf-8")))


def save(folder: Path, decisions: OwnerDecisions) -> None:
    path = owner_path(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    decisions.folder = str(folder.resolve())
    tmp = path.with_suffix(".tmp")
    tmp.write_text(decisions.model_dump_json(indent=1), encoding="utf-8")
    tmp.replace(path)


def approve_gate(folder: Path, stage: str, answer: str = "") -> OwnerDecisions:
    d = load(folder)
    if stage not in d.approved_gates:
        d.approved_gates.append(stage)
    if answer.strip():
        d.answers.append(Answer(text=answer.strip()))
    save(folder, d)
    return d


def add_answer(folder: Path, text: str, reopen: List[str]) -> OwnerDecisions:
    d = load(folder)
    d.answers.append(Answer(text=text.strip(), reopen=reopen))
    save(folder, d)
    return d


def override(folder: Path, stage: str) -> OwnerDecisions:
    d = load(folder)
    if stage not in d.overridden:
        d.overridden.append(stage)
    save(folder, d)
    return d


def approve_safety(folder: Path, fingerprint: Dict[str, Any]) -> OwnerDecisions:
    d = load(folder)
    d.approved_safety = fingerprint
    save(folder, d)
    return d
