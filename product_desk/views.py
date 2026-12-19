"""Architecture views (spec-005 part 2): the project's views index, staleness, and generated views.

`arch/views.yaml` lists the project's main modules (id, path globs) and its views (id, title, kind, file,
the modules each covers, the commit it was last checked against). A view is **stale** when a file of one
of its modules changed since that commit. Some views are generated from the code (Python class diagrams,
the module import graph, JSON Schema of pydantic contracts) and are rewritten by `generate`, never by hand.

A feature's last step: update the views it touched, `generate`, commit, then `stamp` and commit
`arch/views.yaml` ("views checked"), so each view's commit is one that already contains its update.

CLI (CI and Claude use it):
    python -m product_desk.views check [root]          exit 1 when a view is stale or a module has no view
    python -m product_desk.views stamp [root] [ids..]  mark views as checked at HEAD (all when no ids)
    python -m product_desk.views generate [root]       rewrite every generated view
"""

from __future__ import annotations

import argparse
import ast
import importlib
import json
import logging
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

__all__ = ["ViewsIndex", "ViewSpec", "ModuleSpec", "ViewsError", "stale_views", "generate", "INDEX"]

logger = logging.getLogger(__name__)

INDEX = "arch/views.yaml"
Kind = Literal["prd", "mock", "system", "subsystem", "flow", "sequence", "class", "modules", "contract", "state",
               "data", "deploy", "deps", "adr", "tests", "pipeline", "results", "delta", "other"]


class ViewsError(ValueError):
    """A views.yaml problem, worded for the owner."""


class ModuleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str = ""
    paths: List[str]
    subsystem: str = ""


class Generator(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["py-classes", "py-deps", "json-schema"]
    paths: List[str] = Field(default_factory=list)     # py-classes / py-deps: files or globs
    models: List[str] = Field(default_factory=list)    # json-schema: "package.module:ClassName"


class ViewSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    kind: Kind = "other"
    file: str
    modules: List[str] = Field(default_factory=list)
    features: List[str] = Field(default_factory=list)
    checked: str = ""                                  # commit the view was last checked against
    generate: Optional[Generator] = None


class ViewsIndex(BaseModel):
    model_config = ConfigDict(extra="forbid")
    modules: List[ModuleSpec] = Field(default_factory=list)
    views: List[ViewSpec] = Field(default_factory=list)

    @classmethod
    def load(cls, root: Path, index: str = INDEX) -> Optional["ViewsIndex"]:
        path = root / index
        if not path.is_file():
            return None
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            return cls.model_validate(raw)
        except yaml.YAMLError as exc:
            raise ViewsError(f"{index}: not valid YAML") from exc
        except ValidationError as exc:
            first = exc.errors()[0]
            raise ViewsError(f"{index}: key '{'.'.join(map(str, first['loc']))}': {first['msg']}") from exc

    def save(self, root: Path, index: str = INDEX) -> None:
        data = self.model_dump(exclude_defaults=True)
        path = root / index
        old = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        header = "".join(line + "\n" for line in old[:next((i for i, l in enumerate(old) if not l.startswith("#")), len(old))])
        path.write_text(header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")

    def module(self, mid: str) -> Optional[ModuleSpec]:
        return next((m for m in self.modules if m.id == mid), None)


def _git(root: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise ViewsError("git " + " ".join(args) + ": " + out.stderr.strip())
    return out.stdout


def _glob_re(glob: str) -> "re.Pattern[str]":
    """Git-style: `*` and `?` stay inside one folder, `**` crosses folders; a folder name matches all below it."""
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + "(?:/.*)?$")


def _matches(path: str, globs: Iterable[str]) -> bool:
    """True when `path` matches a glob and no `!glob` (exclude) in the list."""
    globs = list(globs)
    if any(_glob_re(g[1:]).match(path) for g in globs if g.startswith("!")):
        return False
    return any(_glob_re(g).match(path) for g in globs if not g.startswith("!"))


def changed_since(root: Path, sha: str) -> List[str]:
    """Files changed since `sha`, committed or not, plus untracked files."""
    files = set(_git(root, "diff", "--name-only", sha, "--").split())
    files |= set(_git(root, "ls-files", "--others", "--exclude-standard").split())
    return sorted(files)


def stale_views(root: Path, index: ViewsIndex) -> Dict[str, str]:
    """view id -> "" when current, "unchecked", or "stale: <n> files in <modules>"."""
    out: Dict[str, str] = {}
    cache: Dict[str, List[str]] = {}
    for v in index.views:
        if not v.checked:
            out[v.id] = "unchecked"
            continue
        try:
            files = cache.setdefault(v.checked, changed_since(root, v.checked))
        except ViewsError as exc:
            out[v.id] = f"unknown ({exc})"
            continue
        hits: List[str] = []
        for mid in v.modules:
            m = index.module(mid)
            if m and any(_matches(f, m.paths) for f in files):
                hits.append(mid)
        out[v.id] = f"stale: {', '.join(hits)} changed" if hits else ""
    return out


def uncovered_modules(index: ViewsIndex) -> List[str]:
    covered = {m for v in index.views for m in v.modules}
    return [m.id for m in index.modules if m.id not in covered]


# ---------- generated views ----------

def _files(root: Path, globs: Iterable[str]) -> List[Path]:
    out: List[Path] = []
    globs = list(globs)
    for g in globs:
        if not g.startswith("!"):
            out.extend(sorted(p for p in root.glob(g) if p.is_file() and p.suffix == ".py"
                              and _matches(p.relative_to(root).as_posix(), globs)))
    return out


def _mid(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name)


def py_classes(root: Path, globs: Iterable[str]) -> str:
    """A mermaid class diagram from the classes in these Python files (public members only)."""
    lines = ["classDiagram", "  direction TB"]
    for path in _files(root, globs):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            lines.append(f"  class {_mid(node.name)} {{")
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) and not item.target.id.startswith("_"):
                    lines.append(f"    +{item.target.id}")
                elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not item.name.startswith("_") or item.name == "__init__"):
                    args = [a.arg for a in item.args.args if a.arg not in ("self", "cls")]
                    lines.append(f"    +{item.name}({', '.join(args)})")
            lines.append("  }")
            for base in node.bases:
                if isinstance(base, ast.Name) and base.id not in ("BaseModel", "object", "Exception", "ValueError", "RuntimeError"):
                    lines.append(f"  {_mid(base.id)} <|-- {_mid(node.name)}")
    return "\n".join(lines)


def py_deps(root: Path, index: ViewsIndex, globs: Iterable[str]) -> str:
    """A mermaid graph of which module (from views.yaml) imports which, read from the code."""
    owner: Dict[str, str] = {}
    for m in index.modules:
        for p in _files(root, m.paths):
            owner[p.relative_to(root).with_suffix("").as_posix().replace("/", ".")] = m.id
    edges = set()
    for path in _files(root, globs):
        src = owner.get(path.relative_to(root).with_suffix("").as_posix().replace("/", "."))
        if not src:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
            for name in names:
                dst = owner.get(name)
                if dst and dst != src:
                    edges.add((src, dst))
    lines = ["flowchart LR"]
    for m in index.modules:
        lines.append(f'  {_mid(m.id)}["{m.title or m.id}"]')
    lines += [f"  {_mid(a)} --> {_mid(b)}" for a, b in sorted(edges)]
    return "\n".join(lines)


def json_schema(root: Path, models: Iterable[str]) -> str:
    """JSON Schema of pydantic models named "package.module:Class", as fenced JSON blocks."""
    sys.path.insert(0, str(root))
    try:
        parts = []
        for ref in models:
            mod, _, cls = ref.partition(":")
            model = getattr(importlib.import_module(mod), cls)
            parts.append(f"## {cls}\n\n`{ref}`\n\n```json\n{json.dumps(model.model_json_schema(), indent=2)}\n```")
        return "\n\n".join(parts)
    finally:
        sys.path.remove(str(root))


def generate(root: Path, index: ViewsIndex) -> List[str]:
    """Rewrite every generated view; returns the files written."""
    written = []
    for v in index.views:
        g = v.generate
        if not g:
            continue
        if g.kind == "py-classes":
            body = "```mermaid\n" + py_classes(root, g.paths) + "\n```"
        elif g.kind == "py-deps":
            body = "```mermaid\n" + py_deps(root, index, g.paths) + "\n```"
        else:
            body = json_schema(root, g.models)
        text = (f"# {v.title}\n\n_Generated from the code by `python -m product_desk.views generate`; "
                f"do not edit by hand._\n\n{body}\n")
        target = root / v.file
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            written.append(v.file)
    return written


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="product_desk.views", description="Check, stamp and generate architecture views.")
    parser.add_argument("command", choices=["check", "stamp", "generate"])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        index = ViewsIndex.load(root)
    except ViewsError as exc:
        print(exc)
        return 2
    if index is None:
        print(f"no {INDEX} in {root}")
        return 2
    if args.command == "generate":
        for f in generate(root, index):
            print("wrote", f)
        return 0
    if args.command == "stamp":
        head = _git(root, "rev-parse", "HEAD").strip()
        for v in index.views:
            if not args.ids or v.id in args.ids:
                v.checked = head
        index.save(root)
        print("stamped", len(args.ids) or len(index.views), "views at", head[:8])
        return 0
    status = stale_views(root, index)
    bad = {k: s for k, s in status.items() if s.startswith("stale")}
    for vid, s in status.items():
        print(f"{vid:24} {s or 'current'}")
    missing = uncovered_modules(index)
    for m in missing:
        print(f"module {m} has no view")
    return 1 if bad or missing else 0


if __name__ == "__main__":
    sys.exit(main())
