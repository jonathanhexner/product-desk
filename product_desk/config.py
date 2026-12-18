"""Read and validate a project's `.desk/desk.yaml` (R2)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)

CONFIG_RELPATH = Path(".desk") / "desk.yaml"
ReaderName = Literal["md_table", "checkboxes", "md_headings", "spec_glob", "runs"]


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


def default_navigator() -> List[NavSource]:
    return [
        NavSource(title="Specs", reader="spec_glob", glob="specs/*/spec.md"),
        NavSource(title="README", reader="md_headings", file="README.md"),
        NavSource(title="Pipeline runs", reader="runs", glob=".desk/runs/*/run.yaml"),
    ]


def default_actions() -> List[ActionSpec]:
    """Used when desk.yaml has no `actions:` key (owner decision 2026-12-18); `actions: []` means none."""
    return [
        ActionSpec(label="Draft spec", prompt="/prd {input}"),
        ActionSpec(label="Code review", prompt="/code-review"),
        ActionSpec(label="Push branch", prompt="push the current branch", needs_approval=True),
    ]


class DeskConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    navigator: List[NavSource] = Field(default_factory=default_navigator)
    render: Optional[str] = None
    roles: Dict[str, str] = Field(
        default_factory=lambda: {"ceo": "top", "eng": "eng", "arch": "arch", "app": "app", "prod": "prod"}
    )
    actions: List[ActionSpec] = Field(default_factory=default_actions)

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
