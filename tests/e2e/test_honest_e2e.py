"""spec-012 in a real browser: dates and Do first on Needs you, stalled specs folded, a spec as numbers and diagrams,
the board's Stalled lane and one count per spec, and the library."""

import json
import os
import subprocess

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (pytest fixtures)
from tests.test_honest import SPEC


def _git(root, *args, when):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)


def _history(root):
    """006 says In Progress but last changed in September; 007 changed yesterday."""
    for name in ("006-old-work", "007-faster-search"):
        (root / "specs" / name).mkdir()
        (root / "specs" / name / "spec.md").write_text(SPEC.replace("spec-007 — Faster search", name), encoding="utf-8")
    roadmap = root / "ROADMAP.md"
    roadmap.write_text(roadmap.read_text(encoding="utf-8").replace(
        "| [002](specs/002-beta/spec.md) | Beta feature | Draft |",
        "| [002](specs/002-beta/spec.md) | Beta feature | Draft |\n| [006](specs/006-old-work/spec.md) | Old work | In Progress |"),
        encoding="utf-8")
    (root / "reports" / "2026-12-20_speed_run").mkdir(parents=True)
    (root / "reports" / "2026-12-20_speed_run" / "report.html").write_text("<h1>Speed run</h1>", encoding="utf-8")
    _git(root, "init", "-q", when="2026-09-01T12:00:00")
    _git(root, "add", "-A", when="2026-09-01T12:00:00")
    _git(root, "commit", "-q", "-m", "old", when="2026-09-01T12:00:00")
    (root / "specs/007-faster-search/spec.md").write_text(SPEC + "\nmore\n", encoding="utf-8")
    _git(root, "commit", "-q", "-am", "new", when="2099-01-01T12:00:00")   # always "recent", whatever today is


def _pid(page):
    return page.evaluate("document.getElementById('proj').value")


def test_needs_you_has_dates_and_do_first(desk, page, sample_project):
    path = sample_project / ".desk/status/002-search.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["decisions"][1].update(priority=1, asked="2026-12-10")
    data["decisions"][0]["answer"] = "as you type"                      # answered in chat: gone from the list
    path.write_text(json.dumps(data), encoding="utf-8")
    open_desk(page, desk)
    cards = page.locator("#needs .ws-notice")
    assert cards.count() == 2
    first = cards.first
    assert "Keep searches in history?" in first.inner_text() and first.locator(".ws-chip.first").inner_text() == "Do first"
    assert "Asked" in first.locator(".ws-when").inner_text() and "Dec" in first.locator(".ws-when").inner_text()
    assert page.errors == []


def test_project_shows_stalled_specs_folded_and_a_spec_as_diagrams(desk, page, sample_project):
    _history(sample_project)
    page.set_viewport_size({"width": 390, "height": 844})
    open_desk(page, desk)
    page.goto(desk["url"] + "#/p/" + _pid(page))
    page.wait_for_selector(".ws-sec.stalled")
    flight = page.locator(".ws-sec.move")
    assert "Faster search" in flight.inner_text() and "006-old-work" not in flight.inner_text()
    stalled = page.locator(".ws-sec.stalled")
    assert stalled.locator(".ws-count").inner_text() == "1"                 # 006; 002 shows as its feature page
    assert "had no change in over 30 days" in stalled.locator("summary").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "50-stalled")
    flight.locator(".sp-card", has_text="Faster search").click()
    page.wait_for_selector("#spec")
    spec = page.locator("#spec")
    assert spec.locator(".br-num b").first.inner_text() == "1 / 3"
    assert spec.locator(".br-chart h3").all_inner_texts() == ["PLAN", "ARCHITECTURE"] or \
        [t.lower() for t in spec.locator(".br-chart h3").all_inner_texts()] == ["plan", "architecture"]
    page.frame_locator("#spec .br-frame iframe").first.locator(".mermaid svg").wait_for(timeout=15000)
    assert spec.locator(".sp-list li").count() == 3
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "51-spec")
    assert page.errors == []


def test_board_counts_once_and_shows_stalled(desk, page, sample_project):
    _history(sample_project)
    open_desk(page, desk)
    page.goto(desk["url"] + "#/p/" + _pid(page) + "/all")
    page.wait_for_selector(".hm-lane.ln-stalled")
    lanes = page.locator(".hm-board", has_text="Roadmap").locator(".hm-lane.ln-stalled")
    assert lanes.locator(".hm-lanehead b").inner_text() == "2" and "Old work" in lanes.inner_text()
    tile = page.locator(".hm-proj.on .hm-sub").inner_text()
    assert tile.startswith("1 of 4 done") and "2 stalled" in tile            # 001, 002, 006, 007: each once
    shot(page, "52-board")
    assert page.errors == []


def test_library_shows_architecture_roadmap_and_reports(desk, page, sample_project):
    _history(sample_project)
    open_desk(page, desk)
    page.goto(desk["url"] + "#/p/" + _pid(page))
    page.locator(".ws-lib-btn", has_text="Reports").click()
    page.wait_for_selector(".ws-doc")
    assert "Speed run" in page.locator(".ws-docs").inner_text()
    page.locator(".ws-lib-btn", has_text="Roadmap").click()
    page.wait_for_selector(".ws-lib-btn[aria-current]:has-text('Roadmap')")
    page.locator(".ws-doc", has_text="Roadmap").click()
    page.wait_for_function("location.hash.indexOf('/doc/ROADMAP.md') > 0")
    assert page.errors == []
