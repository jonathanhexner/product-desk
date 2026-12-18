"""The run file: which stages run, what each reads, and the templates the planner starts from.

The AI may write and edit run.yaml freely; `RunConfig` checks every version, and `safety()` names the fields
whose change needs the owner's approval before the run may start (see owner.py)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

STAGE_ID = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
READ_TOOLS = ["Read", "Grep", "Glob"]
WRITE_TOOLS = ["Edit", "Write"]
MAX_BULLETS = 10
MAX_WORDS = 20
MAX_SUMMARY_WORDS = 40
MAX_STAGE_USD = 5.0                                    # above this a stage's budget needs the owner's approval
DEFAULT_RUN_USD = 15.0                                 # a run stops starting stages past this; raising it needs approval
STOP_VERDICTS = {"block", "park", "drop"}


class ConfigError(ValueError):
    """A run file that can't run, worded for the owner."""


class Stage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    skill: str                                         # .claude/skills/<skill>/SKILL.md (or the project's .desk/skills)
    title: str = ""
    needs: List[str] = Field(default_factory=list)     # stages whose output this one reads
    after: List[str] = Field(default_factory=list)     # stages that must finish first, output not read (cheap stops first)
    always: bool = False                               # runs once its inputs settle, even if some were skipped (summaries)
    kind: Literal["analysis", "build"] = "analysis"    # build: may edit files, only inside the run's git worktree
    in_worktree: bool = False                          # works in the worktree (build stages always do)
    run_tests: bool = False                            # the desk runs the test command: after a build, before a check
    fix_loops: int = Field(default=1, ge=0, le=3)      # build: rounds of "tests failed, fix it"
    gate: bool = False                                 # pause after this stage until the owner approves
    stops_run: bool = False                            # a block / park / drop verdict skips everything after it
    model: Optional[str] = None
    max_usd: float = Field(default=2.0, gt=0, le=50)
    timeout_s: float = Field(default=600.0, gt=0, le=7200)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not STAGE_ID.match(v):
            raise ValueError(f"stage id '{v}' must be lowercase letters, digits and dashes (2-31 characters)")
        return v

    @model_validator(mode="after")
    def _build_in_worktree(self) -> "Stage":
        if self.kind == "build":
            self.in_worktree = True
        return self


class RunConfig(BaseModel):
    """One run: the request, the project, and the stages as a DAG."""

    model_config = ConfigDict(extra="forbid")

    request: str
    project: str                                       # absolute path of the project folder
    template: Literal["understand", "change", "full"]
    reason: str = ""                                   # why this shape was chosen
    concurrency: int = Field(default=3, ge=1, le=8)
    test_command: str = ""                             # run by the desk itself (no shell) for run_tests stages
    max_run_usd: float = Field(default=DEFAULT_RUN_USD, gt=0, le=200)
    stages: List[Stage]

    @model_validator(mode="after")
    def _dag(self) -> "RunConfig":
        ids = [s.id for s in self.stages]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"two stages have the same id: {', '.join(dupes)}")
        known = set(ids)
        for s in self.stages:
            missing = [n for n in s.needs + s.after if n not in known]
            if missing:
                raise ValueError(f"stage '{s.id}' needs unknown stage(s): {', '.join(missing)}")
        order(self.stages)                             # raises on a cycle
        absent = [r for r in REQUIRED[self.template] if r not in known]
        if absent:
            raise ValueError(f"the {self.template} template must keep stage(s): {', '.join(absent)}")
        if self.template != "full" and any(s.kind == "build" for s in self.stages):
            raise ValueError("only the full template may change code (build stages)")
        if any(s.run_tests for s in self.stages) and not self.test_command.strip():
            raise ValueError("a stage has run_tests but the run has no test_command")
        return self

    def stage(self, sid: str) -> Stage:
        return next(s for s in self.stages if s.id == sid)

    def save(self, path: Path) -> None:
        path.write_text(yaml.safe_dump(self.model_dump(exclude_defaults=False), sort_keys=False, allow_unicode=True),
                        encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "RunConfig":
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ConfigError(f"{path}: {exc}") from None
        if not isinstance(data, dict):
            raise ConfigError(f"{path}: not a run file (expected keys request, project, template, stages)")
        try:
            return cls(**data)
        except ValueError as exc:
            raise ConfigError(f"{path}: {plain_errors(exc)}") from None


def plain_errors(exc: ValueError) -> str:
    """Pydantic errors as short lines a person (or the AI editing the file) can act on."""
    errors = getattr(exc, "errors", None)
    if not callable(errors):
        return str(exc)
    lines = []
    for e in errors()[:6]:
        where = ".".join(str(p) for p in e.get("loc", ()))
        msg = str(e.get("msg", "")).removeprefix("Value error, ")
        lines.append(f"{where}: {msg}" if where else msg)
    return "; ".join(lines)


def order(stages: List[Stage]) -> List[str]:
    """Stage ids in an order where every stage comes after what it needs; a cycle is an error."""
    needs = {s.id: set(s.needs) | set(s.after) for s in stages}
    done: List[str] = []
    while needs:
        ready = sorted(k for k, v in needs.items() if v <= set(done))
        if not ready:
            raise ValueError("the stages form a cycle: " + ", ".join(sorted(needs)))
        done.extend(ready)
        for k in ready:
            del needs[k]
    return done


def safety(cfg: RunConfig) -> Dict[str, Any]:
    """The fields whose change needs the owner: gates, stops, code changes, tests, budgets over the cap."""
    return {
        "project": str(Path(cfg.project).resolve()).lower(),
        "template": cfg.template,
        "max_run_usd": cfg.max_run_usd if cfg.max_run_usd > DEFAULT_RUN_USD else None,
        "code_skills": sorted(f"{s.id}={s.skill}" for s in cfg.stages if s.kind == "build" or s.in_worktree or s.run_tests),
        "test_command": cfg.test_command.strip(),
        "gates": sorted(s.id for s in cfg.stages if s.gate),
        "stops": sorted(s.id for s in cfg.stages if s.stops_run),
        "writes_code": sorted(s.id for s in cfg.stages if s.kind == "build"),
        "in_worktree": sorted(s.id for s in cfg.stages if s.in_worktree or s.run_tests),
        "over_budget": sorted(f"{s.id}={s.max_usd:g}" for s in cfg.stages if s.max_usd > MAX_STAGE_USD),
    }


def risky(cfg: RunConfig) -> bool:
    """A run that can change code or run commands; its first plan needs the owner's approval too."""
    s = safety(cfg)
    return bool(s["writes_code"] or s["in_worktree"] or s["test_command"] or s["over_budget"] or s["max_run_usd"])


def safety_diff(old: Optional[Dict[str, Any]], new: Dict[str, Any]) -> List[str]:
    if old is None:
        return [f"{k}: {v}" for k, v in new.items() if v]
    return [f"{k}: {old.get(k)} -> {v}" for k, v in new.items() if old.get(k) != v]


# --- templates: starting points; the AI may reshape them, keeping a template's required stages -----------
PERSONAS = {
    "ceo": ("desk-ceo", "CEO"),
    "program-manager": ("desk-program-manager", "Program manager"),
    "architect": ("desk-architect", "Architect"),
    "eng-lead": ("desk-eng-lead", "Head of engineering"),
    "product-designer": ("desk-product-designer", "Product designer"),
    "app-designer": ("desk-app-designer", "App designer"),
}
REQUIRED: Dict[str, List[str]] = {
    "understand": ["map", "integrate"],
    "change": ["map", "intake", "program-manager", "architect", "integrate"],
    "full": ["map", "intake", "program-manager", "architect", "integrate", "plan-tests", "build", "verify"],
}
DEFAULT_PERSONAS: Dict[str, List[str]] = {
    "understand": ["architect", "eng-lead", "product-designer", "ceo"],
    "change": ["program-manager", "architect", "eng-lead", "app-designer"],
    "full": ["program-manager", "architect", "eng-lead", "product-designer", "app-designer"],
}


def persona(pid: str, needs: List[str], **kw) -> Stage:
    skill, title = PERSONAS[pid]
    return Stage(id=pid, skill=skill, title=title, needs=needs, **kw)


def build_config(request: str, project: Path, template: str, extra: Optional[List[str]] = None,
                 reason: str = "", test_command: str = "") -> RunConfig:
    """The starting DAG for a template: cheap stops first, personas in parallel, then the product lead."""
    people = list(DEFAULT_PERSONAS[template])
    for p in extra or []:
        if p in PERSONAS and p not in people:
            people.append(p)
    if template == "understand":
        stages = [Stage(id="map", skill="desk-cartographer", title="Project map")]
        stages += [persona(p, ["map"]) for p in people]
    else:
        stages = [Stage(id="intake", skill="desk-intake", title="Intake", gate=template == "full", stops_run=True),
                  Stage(id="map", skill="desk-cartographer", title="Project map", after=["intake"])]
        stages.append(persona("program-manager", ["intake"], stops_run=True))
        stages += [persona(p, ["map", "intake"], after=["program-manager"]) for p in people if p != "program-manager"]
    first = [s.id for s in stages if s.id in ("map", "intake")]
    stages.append(Stage(id="integrate", skill="desk-integrator", title="Product lead", needs=first + people,
                        gate=template == "full", always=True))
    if template == "full":
        stages += [
            Stage(id="plan-tests", skill="desk-plan-tests", title="Plan and tests", needs=["integrate", "architect", "eng-lead"]),
            Stage(id="build", skill="desk-build", title="Build", kind="build", needs=["plan-tests"], run_tests=True,
                  max_usd=5.0, timeout_s=1800.0),
            Stage(id="verify", skill="desk-verify", title="Verify", in_worktree=True, run_tests=True,
                  needs=["build", "plan-tests"]),
        ]
    return RunConfig(request=request, project=str(project.resolve()), template=template, reason=reason,
                     test_command=test_command if template == "full" else "", stages=stages)
