"""Owner prefs in `~/.product_desk/prefs.json`: projects, layout, role, pinned items, channel (R4, R14)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)

# PRODUCT_DESK_HOME moves the desk's own files (test copies use it so they never share the owner's bot).
DEFAULT_PATH = Path(os.environ.get("PRODUCT_DESK_HOME") or (Path.home() / ".product_desk")) / "prefs.json"


class PrefsError(ValueError):
    """A prefs.json problem, worded for the owner."""


class PhoneAccess(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hosts: List[str] = Field(default_factory=list)      # e.g. "pc-name.tailnet.ts.net"
    logins: List[str] = Field(default_factory=list)     # Tailscale user logins allowed in


class Prefs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: Path = Field(default=DEFAULT_PATH, exclude=True)
    projects: List[str] = Field(default_factory=list)
    selected: Optional[str] = None
    layout: Dict[str, Any] = Field(default_factory=dict)
    role: Optional[str] = None                         # opens briefs at this role's anchor (R14)
    pinned: Dict[str, List[str]] = Field(default_factory=dict)   # project id -> document paths
    # bypassPermissions is deliberately not a choice (D4).
    permission_mode: Literal["default", "acceptEdits", "plan"] = "default"
    channel: Optional[Dict[str, Any]] = None
    render_ok: List[str] = Field(default_factory=list)
    # Which Claude Code CLI runs the agent: "installed" (on PATH), "bundled" (the SDK's copy) or a path to claude.exe.
    cli: str = "installed"
    # Phone access through `tailscale serve` (spec-005): the desk's tailnet names and the owner's Tailscale logins.
    phone: Optional[PhoneAccess] = None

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


# --- Layout and role (W6, R14) -------------------------------------------------------------
# Only these keys can be changed from the page; permission_mode, channel and the rest stay file-only.

ROLE_PATTERN = r"^[A-Za-z0-9_-]{1,40}$"
MAX_PINNED = 50


class LayoutUpdate(BaseModel):
    """Pane visibility and widths in px; a width of None goes back to the default width."""

    model_config = ConfigDict(extra="forbid")

    nav: Optional[bool] = None                         # navigator shown
    chat: Optional[bool] = None                        # chat panel open (every role keeps it available)
    nav_width: Optional[int] = Field(default=None, ge=160, le=900)
    chat_width: Optional[int] = Field(default=None, ge=240, le=1200)


class PrefsUpdate(BaseModel):
    """What `PUT /api/prefs` may change; keys left out are kept."""

    model_config = ConfigDict(extra="forbid")

    layout: Optional[LayoutUpdate] = None
    role: Optional[str] = Field(default=None, pattern=ROLE_PATTERN)
    pinned: Optional[Dict[str, List[str]]] = None

    def apply(self, prefs: Prefs) -> Prefs:
        """Merge into `prefs` (not saved). An explicit `role: null` clears the role; an empty pinned list drops the project."""
        if self.layout is not None:
            for key in self.layout.model_fields_set:
                value = getattr(self.layout, key)
                if value is None:
                    prefs.layout.pop(key, None)
                else:
                    prefs.layout[key] = value
        if "role" in self.model_fields_set:
            prefs.role = self.role
        for pid, paths in (self.pinned or {}).items():
            clean = list(dict.fromkeys(p.strip() for p in paths if p.strip()))[:MAX_PINNED]
            if clean:
                prefs.pinned[pid] = clean
            else:
                prefs.pinned.pop(pid, None)
        return prefs


def page_prefs(prefs: Prefs) -> Dict[str, Any]:
    """The part of prefs the page reads: layout, role, pinned items (never the channel token)."""
    return {"layout": dict(prefs.layout), "role": prefs.role, "pinned": {k: list(v) for k, v in prefs.pinned.items()}}
