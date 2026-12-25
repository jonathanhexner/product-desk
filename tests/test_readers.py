import pytest

from product_desk.config import DeskConfig, NavSource
from product_desk.navigator import NavigatorIndex
from product_desk.readers import READERS, ReaderError


def read(project, **source):
    src = NavSource(title="T", **source)
    return READERS[src.reader].read(project, src)


def test_md_table_reads_rows_under_heading(sample_project):
    items = read(sample_project, reader="md_table", file="ROADMAP.md", table="Specs")
    assert [(i.label, i.status, i.path) for i in items] == [
        ("001 Alpha feature", "Implemented", "specs/001-alpha/spec.md"),
        ("002 Beta feature", "Draft", "specs/002-beta/spec.md"),
    ]


def test_md_table_missing_heading_is_plain(sample_project):
    with pytest.raises(ReaderError, match="no heading 'Nope'"):
        read(sample_project, reader="md_table", file="ROADMAP.md", table="Nope")


def test_checkboxes_lists_open_items_only(sample_project):
    items = read(sample_project, reader="checkboxes", file="TODO.md")
    assert [(i.label, i.line) for i in items] == [("write the beta tests", 3), ("tidy the README", 5)]


def test_md_headings_open_filter_drops_closed(sample_project):
    items = read(sample_project, reader="md_headings", file="docs/ISSUES.md", filter="open")
    assert [i.label for i in items] == ["ISSUE-1 Login button misaligned", "ISSUE-3 Slow start"]


def test_md_headings_without_filter_keeps_all(sample_project):
    items = read(sample_project, reader="md_headings", file="docs/ISSUES.md")
    assert len(items) == 4


def test_spec_glob_reads_title_and_status(sample_project):
    items = read(sample_project, reader="spec_glob", glob="specs/*/spec.md")
    assert [(i.label, i.status) for i in items] == [
        ("spec-001 — Alpha feature", "Implemented"),
        ("spec-002 — Beta feature", "Draft"),
    ]


@pytest.mark.parametrize("line, status", [
    ("**Status:** Draft · **Created:** 2026-11-01", "Draft"),
    ("**Status**: In Progress", "In Progress"),
    ("Status: **Code Review** (pending review)", "Code Review"),
    ("**Created**: 2026-06-05 · **Status**: Implemented · **Priority**: P2", "Implemented"),
    ("**Status:** In Progress — build started 2026-10-04.", "In Progress"),
    ("**Status**: Implemented (2026-05-29)", "Implemented"),
])
def test_spec_glob_status_formats(tmp_path, line, status):
    spec = tmp_path / "specs" / "001-x" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(f"# Title\n\n{line}\n", encoding="utf-8")
    assert read(tmp_path, reader="spec_glob", glob="specs/*/spec.md")[0].status == status


def test_path_outside_project_is_refused(sample_project):
    with pytest.raises(ReaderError, match="outside the project folder"):
        read(sample_project, reader="checkboxes", file="../../secret.md")


def test_navigator_shows_broken_source_without_failing(sample_project):
    (sample_project / "TODO.md").unlink()
    result = NavigatorIndex(DeskConfig.load(sample_project)).build(sample_project)
    by_title = {s.title: s for s in result.sections}
    assert "TODO.md not found" in by_title["TODO"].error
    assert len(by_title["Roadmap"].items) == 2


def test_runs_reader_lists_pipeline_runs(tmp_path):
    import json as _json
    from product_desk.config import NavSource
    from product_desk.readers import READERS
    run = tmp_path / ".desk" / "runs" / "20261205-1-how-does-it-work"
    run.mkdir(parents=True)
    (run / "run.yaml").write_text("request: How does it work?\nproject: x\n", encoding="utf-8")
    (run / "index.html").write_text("<p>page</p>", encoding="utf-8")
    (run / "state.json").write_text(_json.dumps({"status": "waiting"}), encoding="utf-8")
    (tmp_path / ".desk" / "runs" / "no-page").mkdir()
    (tmp_path / ".desk" / "runs" / "no-page" / "run.yaml").write_text("request: x\n", encoding="utf-8")
    items = READERS["runs"].read(tmp_path, NavSource(title="Runs", reader="runs", glob=".desk/runs/*/run.yaml"))
    assert [(i.label, i.path, i.status) for i in items] == [("How does it work?", ".desk/runs/20261205-1-how-does-it-work/index.html", "waiting")]


def test_md_table_links_are_relative_to_the_table_file(tmp_path):
    (tmp_path / "prds" / "0001-a").mkdir(parents=True)
    (tmp_path / "prds" / "0001-a" / "prd.md").write_text("# A\n", encoding="utf-8")
    (tmp_path / "prds" / "README.md").write_text(
        "| PRD | Status |\n|---|---|\n| [A](0001-a/prd.md) | done |\n| [Top](../ROADMAP.md#x) | open |\n", encoding="utf-8")
    items = read(tmp_path, reader="md_table", file="prds/README.md")
    assert [i.path for i in items] == ["prds/0001-a/prd.md", "ROADMAP.md"]
