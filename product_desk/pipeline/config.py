"""The run file: which stages run, what each reads, and the templates the planner chooses from."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

STAGE_ID = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
READ_TOOLS = ["Read", "Grep", "Glob"]
BUILD_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write", "Bash"]
MAX_BULLETS = 10
MAX_WORDS = 20
MAX_SUMMARY_WORDS = 40
STOP_VERDICTS = {"block", "park", "drop"}


class ConfigError(ValueError):
    """A run file that can't run, worded for the owner."""


class Stage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    skill: str                                         # .claude/skills/<skill>/SKILL.md
    title: str = ""
    needs: List[str] = Field(default_factory=list)     # stages whose output this one reads
    after: List[str] = Field(default_factory=list)     # stages that must finish first, output not read (cheap stops first)
    always: bool = False                               # runs once its inputs settle, even if some were skipped (summaries)
    kind: Literal["analysis", "build"] = "analysis"
    gate: bool = False                                 # pause after this stage until the owner approves
    stops_run: bool = False                            # a block / park / drop verdict skips everything after it
    model: Optional[str] = None
    max_usd: float = 2.0
    timeout_s: float = 600.0
    bash_allow: List[str] = Field(default_factory=list)   # build stages: command prefixes Bash may run

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not STAGE_ID.match(v):
            raise ValueError(f"stage id '{v}' must be lowercase letters, digits and dashes")
        return v


class RunConfig(BaseModel):
    """One run: the request, the project, and the stages as a DAG (written by the planner, checked here)."""

    model_config = ConfigDict(extra="forbid")

    request: str
    project: str                                       # absolute path of the project folder
    template: Literal["understand", "change", "full"]
    reason: str = ""                                   # why the planner chose this template
    concurrency: int = Field(default=3, ge=1, le=8)
    stages: List[Stage]

    @model_validator(mode="after")
    def _dag(self) -> "RunConfig":
        ids = [s.id for s in self.stages]
        if len(ids) != len(set(ids)):
            raise ValueError("two stages have the same id")
        known = set(ids)
        for s in self.stages:
            missing = [n for n in s.needs + s.after if n not in known]
            if missing:
                raise ValueError(f"stage '{s.id}' needs unknown stage(s): {', '.join(missing)}")
        order(self.stages)                             # raises on a cycle
        required = REQUIRED[self.template]
        absent = [r for r in required if r not in known]
        if absent:
            raise ValueError(f"the {self.template} template must keep stage(s): {', '.join(absent)}")
        if self.template != "full" and any(s.kind == "build" for s in self.stages):
            raise ValueError("only the full template may change code (build stages)")
        return self

    def stage(self, sid: str) -> Stage:
        return next(s for s in self.stages if s.id == sid)

    def save(self, path: Path) -> None:
        path.write_text(yaml.safe_dump(self.model_dump(exclude_defaults=False), sort_keys=False, allow_unicode=True),
                        encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "RunConfig":
        try:
            return cls(**yaml.safe_load(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError) as exc:
            raise ConfigError(f"{path}: {exc}") from None
        except ValueError as exc:
            raise ConfigError(f"{path}: {exc}") from None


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


# --- templates: the planner picks one and may add persona stages, never remove the required ones (flaw F1) ---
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
    """The DAG for a template: map (and intake) first, personas in parallel, then the integrator."""
    people = list(DEFAULT_PERSONAS[template])
    for p in extra or []:
        if p in PERSONAS and p not in people:
            people.append(p)
    if template == "understand":
        stages = [Stage(id="map", skill="desk-cartographer", title="Project map")]
        stages += [persona(p, ["map"]) for p in people]
    else:
        # Cheap stops first: intake, then the map and the program manager; the other personas only if it says go.
        stages = [Stage(id="intake", skill="desk-intake", title="Intake", gate=template == "full", stops_run=True),
                  Stage(id="map", skill="desk-cartographer", title="Project map", after=["intake"])]
        stages.append(persona("program-manager", ["intake"], stops_run=True))
        stages += [persona(p, ["map", "intake"], after=["program-manager"]) for p in people if p != "program-manager"]
    first = [s.id for s in stages if s.id in ("map", "intake")]
    stages.append(Stage(id="integrate", skill="desk-integrator", title="Product lead", needs=first + people,
                        gate=template == "full", always=True))
    if template == "full":
        allow = [test_command] if test_command else []
        stages += [
            Stage(id="plan-tests", skill="desk-plan-tests", title="Plan and tests", needs=["integrate", "architect", "eng-lead"]),
            Stage(id="build", skill="desk-build", title="Build", kind="build", needs=["plan-tests"], bash_allow=allow,
                  max_usd=5.0, timeout_s=1800.0),
            Stage(id="verify", skill="desk-verify", title="Verify", kind="build", needs=["build", "plan-tests"],
                  bash_allow=allow),
        ]
    return RunConfig(request=request, project=str(project.resolve()), template=template, reason=reason, stages=stages)
