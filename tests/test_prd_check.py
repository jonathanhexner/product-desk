"""PRD format check (spec-002 R13): a spec missing any of the eight sections is flagged in the navigator."""

from pathlib import Path

from product_desk.config import NavSource
from product_desk.prd_check import SECTIONS, missing_sections, warning
from product_desk.readers import READERS

REPO = Path(__file__).parent.parent
FULL = "\n\n".join(f"## {num}. {name}\n\ntext" for num, name in SECTIONS)


def test_full_spec_passes():
    assert missing_sections(FULL) == [] and warning(FULL) == ""


def test_missing_architecture_flagged():
    text = FULL.replace("## 3a. Architecture", "## 3a. Something else")
    assert missing_sections(text) == ["3a. Architecture"]
    assert warning(text) == "PRD format: missing 3a. Architecture"


def test_heading_inside_code_block_does_not_count():
    text = FULL.replace("## 4a. Code sketches\n\ntext", "```\n## 4a. Code sketches\n```")
    assert missing_sections(text) == ["4a. Code sketches"]


def test_unnumbered_headings_count():
    assert missing_sections(FULL.replace("## 5. New files", "## New files")) == []


def test_this_repos_specs_pass():
    specs = sorted((REPO / "specs").glob("*/spec.md"))
    assert specs and {p.parent.name: missing_sections(p.read_text(encoding="utf-8")) for p in specs} == {
        p.parent.name: [] for p in specs}


def test_spec_glob_reader_carries_warning(sample_project):
    good = sample_project / "specs" / "003-full" / "spec.md"
    good.parent.mkdir()
    good.write_text("# spec-003 — Full\n\n**Status:** Draft\n\n" + FULL, encoding="utf-8")
    items = READERS["spec_glob"].read(sample_project, NavSource(title="Specs", reader="spec_glob", glob="specs/*/spec.md"))
    by_path = {i.path: i.warning for i in items}
    assert by_path["specs/003-full/spec.md"] == ""
    assert by_path["specs/001-alpha/spec.md"].startswith("PRD format: missing 1. Objective, 2. Requirements")
