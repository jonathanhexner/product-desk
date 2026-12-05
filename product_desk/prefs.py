"""Owner prefs in `~/.product_desk/prefs.json`: projects, layout, channel (R4, R14)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)

DEFAULT_PATH = Path.home() / ".product_desk" / "prefs.json"


class PrefsError(ValueError):
    """A prefs.json problem, worded for the owner."""


class Prefs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: Path = Field(default=DEFAULT_PATH, exclude=True)
    projects: List[str] = Field(default_factory=list)
    selected: Optional[str] = None
    layout: Dict[str, Any] = Field(default_factory=dict)
    # bypassPermissions is deliberately not a choice (D4).
    permission_mode: Literal["default", "acceptEdits", "plan"] = "default"
    channel: Optional[Dict[str, Any]] = None
    render_ok: List[str] = Field(default_factory=list)
    # Which Claude Code CLI runs the agent: "installed" (on PATH), "bundled" (the SDK's copy) or a path to claude.exe.
    cli: str = "installed"

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH) -> "Prefs":
        if not path.is_file():
            return cls(path=path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise PrefsError(f"{path}: not valid JSON (line {exc.lineno})") from exc
        if raw.get("permission_mode") == "bypassPermissions":
            raise PrefsError(f"{path}: key 'permission_mode': bypassPermissions is refused by the desk")
        try:
            return cls.model_validate({**raw, "path": path})
        except ValidationError as exc:
            first = exc.errors()[0]
            key = ".".join(str(part) for part in first["loc"])
            raise PrefsError(f"{path}: key '{key}': {first['msg']}") from exc

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(self.path)
        logger.info("prefs saved to %s", self.path)
