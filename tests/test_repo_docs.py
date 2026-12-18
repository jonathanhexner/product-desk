"""This repo carries the review standard the desk's Code review button runs (spec-002 R14)."""

from pathlib import Path

from product_desk.review import COMMAND_FILE, parse_findings

REPO = Path(__file__).parent.parent


def test_review_standard_present():
    checklist = (REPO / "docs" / "CODE_REVIEW_CHECKLIST.md").read_text(encoding="utf-8")
    for n, name in enumerate(["Structure", "Code quality", "Naming", "Layering", "Testability", "Boundary contracts",
                              "Documentation", "Risk register", "Security"], 1):
        assert f"## {n} · {name}" in checklist, name
    command = (REPO / COMMAND_FILE).read_text(encoding="utf-8")
    assert "docs/CODE_REVIEW_CHECKLIST.md" in command and "REVIEW.md" in command and "Part 4: Persona views" in command


def test_command_asks_for_the_table_the_desk_reads():
    command = (REPO / COMMAND_FILE).read_text(encoding="utf-8")
    assert "| # | Finding | Evidence | Status |" in command
    sample = "### High\n\n| # | Finding | Evidence | Status |\n|---|---|---|---|\n| H1 | x | y | Open |\n"
    assert [(f.id, f.severity) for f in parse_findings(sample)] == [("H1", "High")]
