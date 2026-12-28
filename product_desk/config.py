"""Read and validate a project's `.desk/desk.yaml` (R2)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)

CONFIG_RELPATH = Path(".desk") / "desk.yaml"
ReaderName = Literal["md_table", "checkboxes", "md_headings", "spec_glob", "runs", "views"]


class DeskConfigError(ValueError):
    """A desk.yaml problem, worded for the owner: names the file and the key."""


class NavSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    reader: ReaderName
    file: Optional[str] = None
    glob: Optional[str] = None
    table: Optional[str] = None
    filter: Optional[Literal["open"]] = None


class ActionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    prompt: str
    needs_approval: bool = False


class PersonaRef(BaseModel):
    """`personas:` in desk.yaml (spec-002 R2): role -> the subagent file it uses and its brief anchor."""

    model_config = ConfigDict(extra="forbid")

    agent: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")    # a file name in .claude/agents, never a path
    anchor: str = ""


def default_personas() -> Dict[str, PersonaRef]:
    """The default personas (spec-009 R5, owner 2026-12-26); `personas: {}` in desk.yaml means none.
    eng-lead and app-designer stay available to name in desk.yaml."""
    return {"ceo": PersonaRef(agent="ceo", anchor="top"), "user": PersonaRef(agent="user"),
            "product-designer": PersonaRef(agent="product-designer", anchor="prod"),
            "architect": PersonaRef(agent="architect", anchor="arch"), "qa": PersonaRef(agent="qa"),
            "ui-expert": PersonaRef(agent="ui-expert", anchor="app"), "data-engineer": PersonaRef(agent="data-engineer")}


def default_navigator() -> List[NavSource]:
    return [
        NavSource(title="Views", reader="views", file="arch/views.yaml"),
        NavSource(title="Specs", reader="spec_glob", glob="specs/*/spec.md"),
        NavSource(title="README", reader="md_headings", file="README.md"),
        NavSource(title="Pipeline runs", reader="runs", glob=".desk/runs/*/run.yaml"),
    ]


def default_lifecycle() -> List[str]:
    """How any feature gets finished (spec-005); a project's desk.yaml `lifecycle:` replaces it."""
    return ["PRD written", "PRD reviewed", "Plan approved", "Built", "Code reviewed", "Tried for real",
            "CI green", "Merged", "Shipped"]


def default_actions() -> List[ActionSpec]:
    """Used when desk.yaml has no `actions:` key (owner decision 2026-12-18); `actions: []` means none."""
    return [
        ActionSpec(label="Draft spec", prompt="/prd {input}"),
        ActionSpec(label="Code review", prompt="/code-review"),
        ActionSpec(label="Push branch", prompt="push the current branch", needs_approval=True),
    ]


class AppSpec(BaseModel):
    """spec-010: the folder holding the project's web app; the desk serves it at /app/<project id>/."""
    model_config = ConfigDict(extra="forbid")

    dir: str = "."


class DeskConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    navigator: List[NavSource] = Field(default_factory=default_navigator)
    render: Optional[str] = None
    roles: Dict[str, str] = Field(
        default_factory=lambda: {"ceo": "top", "eng": "eng", "arch": "arch", "app": "app", "prod": "prod"}
    )
    actions: List[ActionSpec] = Field(default_factory=default_actions)
    personas: Dict[str, PersonaRef] = Field(default_factory=default_personas)
    # spec-005 feature pages: where Claude keeps one status file per feature, and the steps every feature goes through.
    status_dir: str = ".desk/status"
    lifecycle: List[str] = Field(default_factory=default_lifecycle)
    # spec-009: personas write their opinion of each feature by themselves when its stage changes ("manual": only on a tap).
    opinions: Literal["auto", "manual"] = "auto"
    # spec-010: a web app the desk can open ("Open app"), and this project's own permission mode (never bypass).
    app: Optional[AppSpec] = None
    permission_mode: Optional[Literal["default", "acceptEdits", "plan"]] = None
    allow_commands: List[str] = Field(default_factory=list)    # shell commands that run without a card

    @classmethod
    def load(cls, project_root: Path) -> "DeskConfig":
        """Load `<project_root>/.desk/desk.yaml`; defaults when the file is missing."""
        path = project_root / CONFIG_RELPATH
        if not path.is_file():
            logger.info("no %s, using defaults", path)
            return cls(name=project_root.name)
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            raise DeskConfigError(f"{path}: not valid YAML ({exc.__class__.__name__})") from exc
        if not isinstance(raw, dict):
            raise DeskConfigError(f"{path}: the top level must be a mapping of keys")
        try:
            config = cls.model_validate(raw)
        except ValidationError as exc:
            first = exc.errors()[0]
            key = ".".join(str(part) for part in first["loc"]) or "(top level)"
            raise DeskConfigError(f"{path}: key '{key}': {first['msg']}") from exc
        if not config.name:
            config.name = project_root.name
        return config
