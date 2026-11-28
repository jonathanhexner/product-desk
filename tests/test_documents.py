import os
import sys
import time
from pathlib import Path

import pytest

from product_desk.documents import DocumentError, DocumentService, RenderNeedsOk, split_command

FAKE_RENDER = Path(__file__).parent / "helpers" / "fake_render.py"
RENDER = f'"{sys.executable}" "{FAKE_RENDER}" {{path}}'


def make_stale(md: Path) -> Path:
    """An .html older than its .md."""
    html = md.with_suffix(".html")
    html.write_text("<p>old</p>", encoding="utf-8")
    now = time.time()
    os.utime(md, (now, now))                        # copytree keeps the fixture's old mtimes
    os.utime(html, (now - 60, now - 60))
    return html


def test_stale_markdown_uses_render_command(sample_project):
    md = sample_project / "specs" / "001-alpha" / "spec.md"
    html = make_stale(md)
    writes = []
    doc = DocumentService(sample_project, RENDER, render_ok=True, on_write=writes.append).document("specs/001-alpha/spec.md")
    assert (doc.kind, doc.shown, doc.rendered) == ("html", "specs/001-alpha/spec.html", True)
    assert "rendered spec.md" in html.read_text(encoding="utf-8")
    assert writes == [html]                           # the watcher counts the render as the desk's own


def test_fresh_html_is_not_rendered_again(sample_project):
    md = sample_project / "specs" / "001-alpha" / "spec.md"
    md.with_suffix(".html").write_text("<p>fresh</p>", encoding="utf-8")
    doc = DocumentService(sample_project, RENDER, render_ok=True).document("specs/001-alpha/spec.md")
    assert doc.rendered is False and doc.kind == "html"


def test_markdown_without_render_command(sample_project):
    doc = DocumentService(sample_project, None, render_ok=False).document("ROADMAP.md")
    assert doc.kind == "markdown" and "| Alpha feature |" in doc.text


def test_render_needs_first_use_ok(sample_project):
    make_stale(sample_project / "ROADMAP.md")
    with pytest.raises(RenderNeedsOk) as err:
        DocumentService(sample_project, RENDER, render_ok=False).document("ROADMAP.md")
    assert err.value.command == RENDER
    assert "<p>old</p>" in (sample_project / "ROADMAP.html").read_text(encoding="utf-8")   # nothing ran


def test_render_failure_is_plain(sample_project):
    with pytest.raises(DocumentError, match=r"exit 3.*boom: bad markdown"):
        DocumentService(sample_project, RENDER + " --fail", render_ok=True).document("TODO.md")


def test_render_runs_without_shell(sample_project):
    # A shell would expand "&"; without one it is just an argument the fake script ignores.
    doc = DocumentService(sample_project, f'"{sys.executable}" "{FAKE_RENDER}" "& echo hacked" {{path}}', render_ok=True).document("TODO.md")
    assert doc.rendered


def test_split_command_appends_path_and_keeps_spaces():
    argv = split_command(r'"C:\Program Files\py.exe" D:\tools\md2html.py', Path("D:/p/a.md"))
    assert argv == [r"C:\Program Files\py.exe", r"D:\tools\md2html.py", str(Path("D:/p/a.md"))]


def test_html_is_shown_as_is(sample_project):
    (sample_project / "docs" / "page.html").write_text("<p>hi</p>", encoding="utf-8")
    doc = DocumentService(sample_project, RENDER, render_ok=False).document("docs/page.html")
    assert (doc.kind, doc.shown, doc.rendered) == ("html", "docs/page.html", False)


@pytest.mark.parametrize("rel, message", [
    ("../outside.md", "outside the project folder"),
    (".git/config.md", "hidden folder"),
    ("nope.md", "not found"),
])
def test_refused_paths_are_plain(sample_project, rel, message):
    (sample_project / ".git").mkdir()
    (sample_project / ".git" / "config.md").write_text("x", encoding="utf-8")
    with pytest.raises(DocumentError, match=message):
        DocumentService(sample_project, None, render_ok=False).document(rel)
