"""spec-005 architecture views: index, stale check, generated views, navigator reader."""

import subprocess
from pathlib import Path

import pytest

from product_desk.config import NavSource
from product_desk.readers import READERS
from product_desk.views import ViewsError, ViewsIndex, generate, main, stale_views, uncovered_modules

INDEX = """
modules:
- {id: core, title: Core, paths: [pkg/core.py]}
- {id: api, title: API, paths: [pkg/api.py]}
views:
- {id: system, title: System, kind: system, file: arch/system.md, modules: [core, api]}
- {id: classes, title: Classes, kind: class, file: arch/classes.md, modules: [core], generate: {kind: py-classes, paths: [pkg/core.py]}}
- {id: deps, title: Deps, kind: deps, file: arch/deps.md, modules: [core, api], generate: {kind: py-deps, paths: ["pkg/*.py"]}}
"""


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg/core.py").write_text(
        "class Base:\n    pass\n\nclass Store(Base):\n    name: str\n    def load(self, fid):\n        pass\n"
        "    def _hidden(self):\n        pass\n", encoding="utf-8")
    (tmp_path / "pkg/api.py").write_text("from pkg.core import Store\n", encoding="utf-8")
    (tmp_path / "arch").mkdir()
    (tmp_path / "arch/views.yaml").write_text(INDEX, encoding="utf-8")
    (tmp_path / "arch/system.md").write_text("# System\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    git(tmp_path, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
    return tmp_path


def test_unchecked_until_stamped_then_current(repo):
    assert stale_views(repo, ViewsIndex.load(repo))["system"] == "unchecked"
    assert main(["stamp", str(repo)]) == 0
    assert stale_views(repo, ViewsIndex.load(repo))["system"] == ""


def test_module_change_makes_view_stale_until_view_updated(repo):
    main(["stamp", str(repo)])
    (repo / "pkg/api.py").write_text("from pkg.core import Store\nX = 1\n", encoding="utf-8")
    state = stale_views(repo, ViewsIndex.load(repo))
    assert state["system"] == "stale: api changed" and state["classes"] == ""
    assert main(["check", str(repo)]) == 1
    (repo / "arch/system.md").write_text("# System\nupdated\n", encoding="utf-8")   # the view is updated...
    assert stale_views(repo, ViewsIndex.load(repo))["system"].startswith("stale")   # ...but not yet checked
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "api + view")
    main(["stamp", str(repo)])
    assert stale_views(repo, ViewsIndex.load(repo))["system"] == ""


def test_generated_class_diagram_and_deps_come_from_code(repo):
    written = generate(repo, ViewsIndex.load(repo))
    assert sorted(written) == ["arch/classes.md", "arch/deps.md"]
    classes = (repo / "arch/classes.md").read_text(encoding="utf-8")
    assert "class Store {" in classes and "+load(fid)" in classes and "+name" in classes
    assert "_hidden" not in classes and "Base <|-- Store" in classes
    assert "api --> core" in (repo / "arch/deps.md").read_text(encoding="utf-8")
    assert generate(repo, ViewsIndex.load(repo)) == []                  # unchanged code, nothing rewritten


def test_json_schema_view(repo):
    (repo / "pkg/contract.py").write_text(
        "from pydantic import BaseModel\nclass Card(BaseModel):\n    question: str\n", encoding="utf-8")
    raw = ViewsIndex.load(repo).model_dump()
    raw["views"].append({"id": "c", "title": "C", "file": "arch/c.md",
                         "generate": {"kind": "json-schema", "models": ["pkg.contract:Card"]}})
    index = ViewsIndex.model_validate(raw)
    generate(repo, index)
    assert '"question"' in (repo / "arch/c.md").read_text(encoding="utf-8")


def test_module_without_view_is_reported(repo):
    index = ViewsIndex.load(repo)
    index.modules.append(index.modules[0].model_copy(update={"id": "lonely"}))
    assert uncovered_modules(index) == ["lonely"]


def test_bad_index_is_plain(tmp_path):
    (tmp_path / "arch").mkdir()
    (tmp_path / "arch/views.yaml").write_text("views:\n- {id: x}\n", encoding="utf-8")
    with pytest.raises(ViewsError, match="views.yaml: key 'views.0"):
        ViewsIndex.load(tmp_path)


def test_navigator_reader_lists_views_with_stale_warning(repo):
    main(["stamp", str(repo)])
    (repo / "pkg/core.py").write_text("X = 2\n", encoding="utf-8")
    items = READERS["views"].read(repo, NavSource(title="Views", reader="views", file="arch/views.yaml"))
    by = {i.label: i for i in items}
    assert by["System · system"].path == "arch/system.md"
    assert by["System · system"].warning.startswith("stale")


def test_navigator_reader_without_views_file_is_empty(tmp_path):
    assert READERS["views"].read(tmp_path, NavSource(title="Views", reader="views", file="arch/views.yaml")) == []


def test_product_desk_own_views_are_complete():
    root = Path(__file__).resolve().parents[1]
    index = ViewsIndex.load(root)
    assert index is not None and uncovered_modules(index) == []
    for v in index.views:
        assert (root / v.file).is_file(), v.file


def test_globs_star_stays_in_one_folder_and_excludes_work():
    from product_desk.views import _matches
    assert _matches("lib/agent/run.ts", ["lib/agent/*.ts"])
    assert not _matches("lib/agent/plan/step.ts", ["lib/agent/*.ts"])
    assert _matches("lib/agent/plan/step.ts", ["lib/agent/**"])
    assert _matches("lib/agent/plan/step.ts", ["lib/agent"])                       # a folder covers all below it
    assert not _matches("components/placecard/x.tsx", ["components/**", "!components/placecard/**"])
    assert _matches("components/a.tsx", ["components/**", "!components/placecard/**"])
