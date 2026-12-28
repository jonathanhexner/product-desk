"""spec-012 an honest workspace: answered questions stop counting, dates and priority on every ask, specs read from
the repo with their last change, stalled specs split from moving ones, and the library of architecture and reports."""

import json
import os
import subprocess
from datetime import date

import pytest
from starlette.testclient import TestClient

from product_desk.agent_context import desk_context
from product_desk.app import create_app
from product_desk.library import library
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from product_desk.specs_board import lane, spec_items, spec_page
from product_desk.workspace import notices, timeline

TOKEN = "test-token"

SPEC = """# spec-007 — Faster search

**Status:** In Progress · owner asked 2026-11-01

## 1. Objective
Search answers in under a second on a phone.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | Results in under 1 s | `tests/test_x.py::test_fast` |
| R2 | ◐ | Results as you type | `tests/test_x.py::test_live` |
| R3 | ○ | Typos forgiven | real: owner try |

## 3. Plan

```mermaid
flowchart TB
  A["index"] --> B{{"R1"}}
```

## 3a. Architecture

```mermaid
flowchart LR
  P["page"] -- "HTTP" --> S["server"]
```
"""


@pytest.fixture
def registry(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    return registry


def _status(root, fid="002-search"):
    path = root / ".desk/status" / f"{fid}.json"
    return path, json.loads(path.read_text(encoding="utf-8"))


def _git(root, *args, when=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)


def test_answered_in_status_file_is_not_a_notice(registry, sample_project):
    """R1: the owner answered in chat; the agent wrote `answer`; it no longer needs the owner, here or on the page."""
    path, data = _status(sample_project)
    data["decisions"][0]["answer"] = "live, as you type"
    path.write_text(json.dumps(data), encoding="utf-8")
    titles = [n.title for n in notices(registry)]
    assert "Show results as you type?" not in titles and "Keep searches in history?" in titles
    client = TestClient(create_app(registry, TOKEN), base_url="http://127.0.0.1:8765", client=("127.0.0.1", 50000))
    pid = registry.all()[0].id
    page = client.get(f"/api/status/002-search?project={pid}", headers={"X-Desk-Token": TOKEN}).json()
    assert page["answers"][data["decisions"][0]["id"]]["choice"] == "live, as you type"


def test_notices_have_since_and_sort_by_priority(registry, sample_project):
    """R2, R3: every ask has a date; priority 1 first, then the oldest; an odd priority never breaks the page."""
    path, data = _status(sample_project)
    data["updated"] = "2026-12-20T10:00"
    data["decisions"][0].update(asked="2026-12-01", priority=2)
    data["decisions"][1].update(asked="2026-12-10", priority=1)
    data["next"].append({"who": "you", "what": "Look at the new icon", "when": "now", "ask": "look", "priority": 9})
    path.write_text(json.dumps(data), encoding="utf-8")
    got = notices(registry)
    assert got[0].title == "Keep searches in history?" and got[0].priority == 1
    assert got[1].title == "Show results as you type?" and got[1].since == "2026-12-01"
    assert all(n.since for n in got)
    assert [n.priority for n in got if n.title == "Look at the new icon"] == [3]
    assert [n.since for n in got if n.title == "Look at the screenshots of the results list"] == ["2026-12-20T10:00"]


def test_spec_items_read_status_requirements_and_date(registry, sample_project):
    """R4: title, status, requirement counts, a date, one entry per folder; diagrams under their section names."""
    folder = sample_project / "specs" / "007-faster-search"
    folder.mkdir()
    (folder / "spec.md").write_text(SPEC, encoding="utf-8")
    project = registry.all()[0]
    items = {i.folder: i for i in spec_items(project)}
    assert set(items) >= {"specs/001-alpha", "specs/002-beta", "specs/007-faster-search"}
    it = items["specs/007-faster-search"]
    assert (it.title, it.short, it.lane, it.number) == ("spec-007 — Faster search", "In Progress", "doing", "007")
    assert (it.req_done, it.req_part, it.req_total) == (1, 1, 3)
    assert it.changed and not it.stalled                   # untracked: the file's own date, today
    assert items["specs/001-alpha"].lane == "done" and items["specs/002-beta"].lane == "plan"
    page = spec_page(project, "specs/007-faster-search")
    assert page.objective == "Search answers in under a second on a phone."
    assert [d.title for d in page.diagrams] == ["Plan", "Architecture"]
    assert [r.state for r in page.requirements] == ["done", "part", "todo"]
    assert lane("In review (owner)") == "review" and lane("Implemented, then parked") == "done"


def test_stalled_specs_are_split_from_active(registry, sample_project):
    """R5: an open spec with no commit in 30 days is stalled; a done one never is; the timeline lists open specs only."""
    for name in ("007-old-work", "008-new-work"):
        (sample_project / "specs" / name).mkdir()
        (sample_project / "specs" / name / "spec.md").write_text(SPEC.replace("Faster search", name), encoding="utf-8")
    _git(sample_project, "init", "-q")
    _git(sample_project, "add", "-A")
    _git(sample_project, "commit", "-q", "-m", "old", when="2026-09-01T12:00:00")
    (sample_project / "specs/008-new-work/spec.md").write_text(SPEC + "\nmore\n", encoding="utf-8")
    _git(sample_project, "commit", "-q", "-am", "new", when="2026-12-27T12:00:00")
    project = registry.all()[0]
    items = {i.folder: i for i in spec_items(project, today=date(2026, 12, 28))}
    assert items["specs/007-old-work"].stalled and items["specs/007-old-work"].changed == "2026-09-01"
    assert not items["specs/008-new-work"].stalled and items["specs/008-new-work"].days == 1
    assert not items["specs/001-alpha"].stalled             # done stays done, however old
    t = timeline(registry, project)
    assert {i.lane for i in t.specs} <= {"plan", "doing", "review"}
    assert t.last_change == "2026-12-27"


def test_agent_context_names_answer_asked_priority(sample_project):
    """R8: agents are told to record answers given anywhere, date and rank asks, ask once, and save reports."""
    from product_desk.config import DeskConfig
    text = desk_context(sample_project, DeskConfig())
    for word in ("`answer`", "`asked`", "`priority`", "one ask in one place", ".desk/reports/"):
        assert word.lower() in text.lower(), word


def test_library_lists_views_plans_and_dated_reports(registry, sample_project):
    """The library: architecture views grouped, the roadmap, reports newest first with their dates."""
    (sample_project / "reports" / "2026-12-20_speed_run").mkdir(parents=True)
    (sample_project / "reports" / "2026-12-20_speed_run" / "report.html").write_text("<p>ok</p>", encoding="utf-8")
    (sample_project / ".desk" / "reports").mkdir(parents=True)
    (sample_project / ".desk" / "reports" / "2026-12-27-phone-check.md").write_text("# ok", encoding="utf-8")
    (sample_project / "docs" / "CODE_REVIEW_CHECKLIST.md").write_text("# not a report", encoding="utf-8")
    lib = library(registry.all()[0])
    assert [d.file for d in lib.plans][:1] == ["ROADMAP.md"]
    assert [(d.date, d.title) for d in lib.reports][:2] == [("2026-12-27", "Phone check"), ("2026-12-20", "Speed run")]
    assert all("CHECKLIST" not in d.file for d in lib.reports)
