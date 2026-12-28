"""Start a new app from the phone and open what was built (spec-010).

`POST /api/projects/new` makes a folder under the apps root, a git repo, a desk.yaml with `app:` and a CLAUDE.md
that asks for a plain web app the desk can show. `GET /app/{pid}/...` serves that app's files (the project's
`app.dir`, never dot files) so the phone opens it through the same Tailscale address as the desk.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import yaml
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from product_desk.projects import ProjectError, ProjectRegistry

__all__ = ["NewProject", "apps_root", "check_command", "create_project", "desk_yaml", "slug", "starter_router"]

logger = logging.getLogger(__name__)

APP_LIFECYCLE = ["Idea", "Building", "Built", "You tried it", "Changes", "Done"]
GIT_SAFE = ["git status", "git add", "git commit", "git log", "git diff", "git show"]


def check_command() -> str:
    """The one command Claude runs to check a new app; forward slashes so Git Bash and PowerShell both take it."""
    exe = Path(sys.executable).as_posix()
    return (f'"{exe}"' if " " in exe else exe) + " -m product_desk.check_app"


def desk_yaml(title: str) -> dict:
    """A new app's desk.yaml: Open app, no card for file edits, the check command or safe git; no developer
    buttons or personas on its chat; a short lifecycle that fits a small app."""
    return {"name": title, "app": {"dir": "."}, "permission_mode": "acceptEdits",
            "allow_commands": [check_command(), *GIT_SAFE], "actions": [], "personas": {}, "opinions": "manual",
            "lifecycle": APP_LIFECYCLE}

RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))}

CLAUDE_MD = """# {name}

{idea}

## Rules for Claude
- The owner's first message is the idea: build a first working version right away, without asking questions first.
- The owner often works from a phone through the product desk and is not reading code. Reply in plain words:
  first what they can now do, then (one line) what to try. Two to four lines in all.
- Build a plain web app: `index.html` at the top of this folder, with CSS and JavaScript next to it. No build step,
  no server, no packages to install. Libraries only from a CDN with an exact version.
- The desk shows the app at its "Open app" button (it serves this folder as is), so `index.html` must work when
  opened from there. Use relative links. Save data in `localStorage`.
- It must look right on a phone (390 px wide, no side scroll) and on a PC, in light AND dark mode
  (`prefers-color-scheme`). Every input has a visible label; tap targets at least 44 px; text contrast 4.5:1.
- Check your work with exactly this command (it runs without asking the owner; nothing else is needed, don't look
  for browsers or other tools): `{check}`
  It loads the page at phone size in light and dark and prints any problem. Fix problems and run it again.
- Then save the work with two separate commands, exactly in this form (they run without asking):
  `git add -A`, then `git commit -m "<one-line message>" -m "Co-Authored-By: ..."` (more lines = more `-m`).
  No `;`, no here-strings, no `$(...)`: those make the owner approve a card on the phone, as does any other
  shell command, so avoid them.
- Keep the feature page short: `.desk/status/<id>.json` with the steps above as its lifecycle.
"""


class NewProject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    idea: str = Field(default="", max_length=4000)


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        raise ProjectError("give the project a name with at least one letter or digit")
    s = s[:40].strip("-")
    if s in RESERVED:
        raise ProjectError(f"Windows keeps the name '{s}' for itself; pick another name")
    return s


def apps_root() -> Path:
    """Where new apps go: PRODUCT_DESK_APPS, else D:\\desk-apps when there is a D: drive, else ~/desk-apps."""
    if os.environ.get("PRODUCT_DESK_APPS"):
        return Path(os.environ["PRODUCT_DESK_APPS"])
    d = Path("D:/")
    return (d / "desk-apps") if d.is_dir() else Path.home() / "desk-apps"


def create_project(root: Path, name: str, idea: str = "") -> Path:
    folder = root / slug(name)
    if folder.exists():
        raise ProjectError(f"you already have an app called {folder.name}; pick another name")
    title = " ".join(name.split())                       # no newlines or tabs in the name
    try:
        (folder / ".desk").mkdir(parents=True)
        desk = yaml.safe_dump(desk_yaml(title), allow_unicode=True, sort_keys=False)
        (folder / ".desk" / "desk.yaml").write_text(desk, encoding="utf-8")
        (folder / "CLAUDE.md").write_text(CLAUDE_MD.format(name=title, idea=idea.strip() or "A new app.", check=check_command()), encoding="utf-8")
        (folder / ".gitignore").write_text(".desk/runs/\n", encoding="utf-8")
    except OSError as exc:
        shutil.rmtree(folder, ignore_errors=True)
        raise ProjectError(f"could not make the project folder ({exc.strerror or exc})") from exc
    try:
        subprocess.run(["git", "init", "-q"], cwd=folder, check=True, capture_output=True, timeout=30)
        subprocess.run(["git", "add", "-A"], cwd=folder, check=True, capture_output=True, timeout=30)
        subprocess.run(["git", "commit", "-q", "-m", "Start " + title], cwd=folder, check=True,
                       capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:   # the project still works without git
        logger.warning("git setup failed in %s: %s", folder, exc)
    return folder


def _app_file(base: Path, rel: str) -> Optional[Path]:
    parts = [p for p in rel.replace("\\", "/").split("/") if p]
    if any(p.startswith(".") or p == ".." for p in parts):
        return None
    target = (base.joinpath(*parts) if parts else base).resolve()
    if base != target and base not in target.parents:
        return None
    # resolve() expands Windows short names (GIT~1 is .git): judge the real path, not the typed one.
    if any(p.startswith(".") for p in target.relative_to(base).parts):
        return None
    if target.is_dir():
        target = target / "index.html"
    return target if target.is_file() else None


def starter_router(registry: ProjectRegistry, root: Optional[Path] = None) -> APIRouter:
    router = APIRouter()

    @router.post("/api/projects/new")
    def new_project(body: NewProject) -> dict:
        try:
            folder = create_project(root or apps_root(), body.name, body.idea)
            project = registry.add(folder)
            registry.select(project.id)
        except ProjectError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"id": project.id, "name": project.name, "root": str(project.root),
                "app": f"/app/{project.id}/"}

    @router.get("/app/{pid}")
    def app_slash(pid: str) -> RedirectResponse:
        return RedirectResponse(f"/app/{pid}/")

    @router.get("/app/{pid}/{rel:path}")
    def app_file(pid: str, rel: str) -> FileResponse:
        try:
            project = registry.get(pid)
        except ProjectError:
            raise HTTPException(status_code=404, detail="no such project")
        if project.config.app is None:
            raise HTTPException(status_code=404, detail="this project has no app to open (desk.yaml app:)")
        base = (project.root / project.config.app.dir).resolve()
        target = _app_file(base, rel)
        if target is None:
            msg = "the app has no index.html yet" if not rel else "not found"
            raise HTTPException(status_code=404, detail=msg)
        return FileResponse(target, headers={"Cache-Control": "no-store"})

    return router
