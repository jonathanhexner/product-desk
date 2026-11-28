"""Document pane: serve `.html` as is, render stale `.md` with the project's render command (R5)."""

from __future__ import annotations

import logging
import shlex
import subprocess
from pathlib import Path
from typing import Callable, List, Literal, Optional

from pydantic import BaseModel

from product_desk.readers import ReaderError, safe_path

logger = logging.getLogger(__name__)

RENDER_TIMEOUT_S = 120
SHOWN = {".md", ".html", ".htm", ".txt", ".yaml", ".yml", ".json"}


class DocumentError(ValueError):
    """A document that can't be shown, worded for the owner."""


class RenderNeedsOk(DocumentError):
    """The project's render command hasn't been OK'd by the owner yet."""

    def __init__(self, command: str) -> None:
        super().__init__(f"this project wants to run a render command first: {command}")
        self.command = command


class Document(BaseModel):
    path: str                                       # project-relative, as asked for
    kind: Literal["html", "markdown", "text"]
    shown: str                                      # project-relative file the pane loads
    text: str = ""                                  # markdown or text body; empty for html
    rendered: bool = False                          # True when the render command just ran


def render_key(project_root: Path, command: str) -> str:
    """What prefs.render_ok stores: a changed command needs a new OK."""
    return f"{project_root.resolve()}|{command}"


def split_command(command: str, path: Path) -> List[str]:
    """Split a render command into argv without a shell; `{path}` becomes the .md path."""
    args = [a[1:-1] if len(a) > 1 and a[0] == a[-1] == '"' else a for a in shlex.split(command, posix=False)]
    if not args:
        raise DocumentError("the render command in desk.yaml is empty")
    if not any("{path}" in a for a in args):
        args.append("{path}")
    return [a.replace("{path}", str(path)) for a in args]


class DocumentService:
    def __init__(self, project_root: Path, render_cmd: Optional[str], render_ok: bool,
                 on_write: Callable[[Path], None] = lambda _p: None) -> None:
        self.project_root = project_root.resolve()
        self.render_cmd = render_cmd
        self.render_ok = render_ok
        self.on_write = on_write

    def _rel(self, path: Path) -> str:
        return path.relative_to(self.project_root).as_posix()

    def resolve(self, rel: str) -> Path:
        """A shown file inside the project, not under a dot folder such as .git."""
        try:
            path = safe_path(self.project_root, rel)
        except ReaderError as exc:
            raise DocumentError(str(exc)) from None
        parts = path.relative_to(self.project_root).parts
        if any(p.startswith(".") for p in parts[:-1]) and parts[0] != ".desk":
            raise DocumentError(f"'{rel}' is in a hidden folder")
        if not path.is_file():
            raise DocumentError(f"{rel} not found")
        return path

    def document(self, rel: str) -> Document:
        path = self.resolve(rel)
        suffix = path.suffix.lower()
        if suffix not in SHOWN:
            raise DocumentError(f"the desk doesn't show {suffix or 'extensionless'} files")
        if suffix in (".html", ".htm"):
            return Document(path=rel, kind="html", shown=self._rel(path))
        if suffix != ".md":
            return Document(path=rel, kind="text", shown=self._rel(path), text=path.read_text(encoding="utf-8"))
        if not self.render_cmd:
            return Document(path=rel, kind="markdown", shown=self._rel(path), text=path.read_text(encoding="utf-8"))
        html, rendered = self.ensure_fresh(path)
        return Document(path=rel, kind="html", shown=self._rel(html), rendered=rendered)

    def ensure_fresh(self, md_path: Path) -> tuple[Path, bool]:
        """The .html next to `md_path`, rendered first when missing or older than the .md."""
        html = md_path.with_suffix(".html")
        if html.is_file() and html.stat().st_mtime >= md_path.stat().st_mtime:
            return html, False
        if not self.render_ok:
            raise RenderNeedsOk(self.render_cmd or "")
        argv = split_command(self.render_cmd or "", md_path)
        logger.info("rendering %s", self._rel(md_path))
        self.on_write(html)
        try:
            done = subprocess.run(argv, cwd=self.project_root, shell=False, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=RENDER_TIMEOUT_S)
        except FileNotFoundError:
            raise DocumentError(f"render command not found: {argv[0]}") from None
        except subprocess.TimeoutExpired:
            raise DocumentError(f"render command took longer than {RENDER_TIMEOUT_S} s") from None
        if done.returncode != 0:
            tail = (done.stderr or done.stdout).strip().splitlines()[-3:]
            raise DocumentError(f"render command failed (exit {done.returncode}): " + " / ".join(tail))
        if not html.is_file() or html.stat().st_mtime < md_path.stat().st_mtime:
            raise DocumentError(f"render command ran but wrote no {html.name}")
        return html, True
