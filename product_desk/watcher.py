"""Watch a project's files and report changes, telling the session's own edits from outside ones (R6)."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Awaitable, Callable, Dict, Iterable, List, Literal, Set

from pydantic import BaseModel

logger = logging.getLogger(__name__)

# How long after mark_own() a change to that file still counts as the session's own.
OWN_WINDOW_S = 10.0


class Change(BaseModel):
    path: str                                            # project-relative
    kind: Literal["created", "modified", "deleted"]
    origin: Literal["own", "turn", "outside"]            # turn = changed while a Bash call ran


class FileWatcher:
    """Polls a small set of files and globs; the whole tree of a big repo is too slow to walk."""

    def __init__(self, project_root: Path, patterns: Iterable[str]) -> None:
        self.project_root = project_root.resolve()
        self.patterns: Set[str] = set(patterns)
        self._own: Dict[Path, float] = {}
        self._bash_calls = 0
        self._mtimes: Dict[Path, float] = self._scan()

    def _scan(self) -> Dict[Path, float]:
        found: Dict[Path, float] = {}
        for pattern in self.patterns:
            paths = self.project_root.glob(pattern) if any(c in pattern for c in "*?[") else [self.project_root / pattern]
            for path in paths:
                try:
                    found[path.resolve()] = path.stat().st_mtime
                except OSError:
                    continue
        return found

    def watch(self, rel: str) -> None:
        """Add a file (the open document, its rendered .html) without reporting it as new."""
        if rel in self.patterns:
            return
        self.patterns.add(rel)
        path = (self.project_root / rel).resolve()
        if path.is_file():
            self._mtimes[path] = path.stat().st_mtime

    def mark_own(self, path: Path) -> None:
        """The session (an Edit / Write tool, or the desk's render) is about to write `path`."""
        self._own[path.resolve()] = time.monotonic() + OWN_WINDOW_S

    def bash_started(self) -> None:
        self._bash_calls += 1

    def bash_finished(self) -> None:
        self._bash_calls = max(0, self._bash_calls - 1)

    def turn_finished(self) -> None:
        """A denied or interrupted Bash call never reports back; a finished turn has none running."""
        self._bash_calls = 0

    def _origin(self, path: Path) -> Literal["own", "turn", "outside"]:
        until = self._own.pop(path, 0.0)
        if until >= time.monotonic():
            return "own"
        return "turn" if self._bash_calls else "outside"

    def changes(self) -> List[Change]:
        """Files created, modified or deleted since the last call."""
        now = self._scan()
        out: List[Change] = []
        for path, mtime in now.items():
            before = self._mtimes.get(path)
            if before is None or before != mtime:
                kind = "created" if before is None else "modified"
                out.append(Change(path=self._rel(path), kind=kind, origin=self._origin(path)))
        for path in self._mtimes.keys() - now.keys():
            out.append(Change(path=self._rel(path), kind="deleted", origin=self._origin(path)))
        self._mtimes = now
        return sorted(out, key=lambda c: c.path)

    def _rel(self, path: Path) -> str:
        try:
            return path.relative_to(self.project_root).as_posix()
        except ValueError:
            return str(path)

    async def run(self, on_changes: Callable[[List[Change]], Awaitable[None]], interval: float = 1.0) -> None:
        """Poll until cancelled; hand each non-empty batch to `on_changes`."""
        while True:
            await asyncio.sleep(interval)
            try:
                batch = await asyncio.to_thread(self.changes)
            except Exception:                            # a bad scan must not stop the watcher
                logger.exception("file scan failed")
                continue
            if batch:
                await on_changes(batch)


def patterns_for(config_navigator: Iterable, render: bool, status_dir: str = "") -> List[str]:
    """What to watch for a project: desk.yaml, each navigator file or glob, their .html when rendering,
    and the feature status files (spec-005)."""
    out = [".desk/desk.yaml"]
    if status_dir:
        out.append(status_dir.rstrip("/") + "/*.json")
    for source in config_navigator:
        for pattern in (source.file, source.glob):
            if pattern:
                out.append(pattern)
                if render and pattern.endswith(".md"):
                    out.append(pattern[:-3] + ".html")
    return out
