"""Code review on the desk (spec-002 R9-R12): parse REVIEW.md, write decisions back, the Implemented gate, routes."""

from datetime import date
from pathlib import Path

import pytest

from product_desk.review import (
    ReviewError, apply_decision, blockers, decision_status, fix_prompt, mark_implemented, parse_findings,
    review_prompt,
)
from tests.helpers.fake_sdk import delta, init, result
from tests.test_actions import RecordingSession
from tests.test_chat_app import TOKEN, desk, until

FIXTURES = Path(__file__).parent / "fixtures" / "reviews"
SAMPLE = (FIXTURES / "sample_REVIEW.md").read_text(encoding="utf-8")   # made-up, shaped like a real REVIEW.md
REPO = Path(__file__).parent.parent
DAY = date(2026, 12, 18)

REVIEW = """# spec-002 — Code review

## Part 2: Findings

### High

| # | Finding | Evidence | Status |
|---|---|---|---|
| H1 | Gate not enforced | `review.py:10` | Open |

### Medium

| # | Finding | Ticket |
|---|---|---|
| M1 | Panel flickers | TODO |

### Low
- **L1** `app.py` is long.

## Part 3: Verdict per area

| § | Area | Verdict | Notes |
|---|---|---|---|
| 5 | Testability | **fail** | H1 |
"""


def spec_folder(root: Path, review: str = REVIEW, status: str = "**Status:** Code Review · **Created:** 2026-12-01") -> str:
    folder = root / "specs" / "003-gamma"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(f"# spec-003 — Gamma\n\n{status}\n\n## 1. Objective\n", encoding="utf-8")
    if review:
        (folder / "REVIEW.md").write_text(review, encoding="utf-8")
    return "specs/003-gamma"


def add_command(root: Path) -> None:
    cmd = root / ".claude" / "commands" / "code-review.md"
    cmd.parent.mkdir(parents=True)
    cmd.write_text("Apply the checklist; write REVIEW.md.\n", encoding="utf-8")


def test_parse_findings_table():
    found = parse_findings(SAMPLE)
    assert [(f.id, f.severity) for f in found] == [
        ("H1", "High"), ("H2", "High"), ("M1", "Medium"), ("M2", "Medium"), ("M3", "Medium"), ("M4", "Medium"),
        ("L1", "Low"), ("L2", "Low"), ("L3", "Low"), ("L4", "Low"), ("L5", "Low")]
    h1 = found[0]
    assert h1.text.startswith("The export path has no real-data proof") and "**" not in h1.text
    assert h1.evidence == "updates.md 2026-10-31; R5 R6 R9" and h1.status == "Open: needs a real run"
    assert found[2].ticket == "ISSUE-8" and found[2].status == ""
    assert [f.id for f in blockers(found)] == ["H1", "H2"]          # the verdict table is not read as findings


def test_parse_bullet_findings_from_this_repo():
    found = parse_findings((REPO / "specs" / "003-ask-from-page" / "REVIEW.md").read_text(encoding="utf-8"))
    assert [f.id for f in found] == ["L1", "L2", "L3", "L4", "L5", "L6"]
    assert {f.severity for f in found} == {"Low"} and blockers(found) == []


def test_waive_needs_reason():
    with pytest.raises(ReviewError, match="needs a reason"):
        decision_status("waive", "   ")
    assert decision_status("waive", "fine | for now\n", DAY) == "Waived 2026-12-18: fine / for now"
    assert decision_status("accept", "", DAY) == "Accepted 2026-12-18"
    assert decision_status("fix", "", DAY) == "Fix requested 2026-12-18"


def test_decision_written_back():
    text, _ = apply_decision(REVIEW, "H1", "Waived 2026-12-18: owner accepts the risk")
    assert "| H1 | Gate not enforced | `review.py:10` | Waived 2026-12-18: owner accepts the risk |" in text
    text, _ = apply_decision(text, "M1", "Accepted 2026-12-18")                 # table had no Status column
    assert "| # | Finding | Ticket | Status |" in text and "| M1 | Panel flickers | TODO | Accepted 2026-12-18 |" in text
    text, _ = apply_decision(text, "L1", "Accepted 2026-12-18")
    text, _ = apply_decision(text, "L1", "Fixed 2026-12-19: split")              # a second decision replaces the first
    assert "- **L1** `app.py` is long. · **Status:** Fixed 2026-12-19: split" in text
    assert {f.id: f.status for f in parse_findings(text)} == {
        "H1": "Waived 2026-12-18: owner accepts the risk", "M1": "Accepted 2026-12-18", "L1": "Fixed 2026-12-19: split"}
    assert text.endswith("| 5 | Testability | **fail** | H1 |\n")                # the rest is untouched
    with pytest.raises(ReviewError, match="H9 is not in REVIEW.md") as err:
        apply_decision(REVIEW, "H9", "Accepted")
    assert err.value.status == 409


def test_high_blocks_implemented():
    assert [f.id for f in blockers(parse_findings(REVIEW))] == ["H1"]
    accepted, _ = apply_decision(REVIEW, "H1", "Accepted 2026-12-18")            # agreeing is not fixing
    assert [f.id for f in blockers(parse_findings(accepted))] == ["H1"]
    for closed in ("Fixed 2026-12-19: x", "Waived 2026-12-18: y", "✅ RESOLVED 2026-05-19", "Resolved"):
        assert blockers(parse_findings(apply_decision(REVIEW, "H1", closed)[0])) == []


def test_mark_implemented_rewrites_status_only():
    spec = "# s\n\n**Status:** Approved (owner, 2026-12-18) · **Created:** 2026-11-28\n\nStatus: other\n"
    assert mark_implemented(spec, DAY) == "# s\n\n**Status:** Implemented (2026-12-18) · **Created:** 2026-11-28\n\nStatus: other\n"
    assert mark_implemented("Status: **Draft**\n", DAY) == "Status: **Implemented (2026-12-18)**\n"
    with pytest.raises(ReviewError, match="no Status line"):
        mark_implemented("# no status\n")


def test_prompts_name_the_spec_and_quote_the_finding():
    assert review_prompt("specs/003-gamma") == "/code-review specs/003-gamma"
    finding = parse_findings(REVIEW)[0]
    prompt = fix_prompt("specs/003-gamma", finding)
    assert prompt.startswith('Fix finding H1 (High) from specs/003-gamma/REVIEW.md: "Gate not enforced".')
    assert "Fixed <date>" in prompt


def test_action_runs_project_command(sample_project, prefs_path):
    spec = spec_folder(sample_project, review="")
    registry, client = desk(sample_project, prefs_path, [[init(), delta("Reviewing."), result()]])
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        state = client.get(f"/api/review?project={pid}&spec={spec}").json()
        assert state["exists"] is False and state["has_command"] is False and state["can_implement"] is False
        missing = client.post("/api/review/run", json={"project": pid, "spec": spec})
        assert missing.status_code == 400 and ".claude/commands/code-review.md" in missing.json()["detail"]
        add_command(sample_project)
        sent = client.post("/api/review/run", json={"project": pid, "spec": spec})
        assert sent.status_code == 200 and sent.json()["prompt"] == "/code-review specs/003-gamma"
        assert until(ws, "turn_start")["prompt"] == "/code-review specs/003-gamma"
        until(ws, "turn_done")


def test_review_routes_decide_and_gate(sample_project, prefs_path):
    spec = spec_folder(sample_project)
    registry, client = desk(sample_project, prefs_path, [])
    pid = registry.selected.id
    session = registry._sessions[pid] = RecordingSession()
    review_md = sample_project / spec / "REVIEW.md"
    with client:
        state = client.get(f"/api/review?project={pid}&spec={spec}").json()
        assert [f["id"] for f in state["findings"]] == ["H1", "M1", "L1"]
        assert state["blockers"] == ["H1"] and state["spec_status"] == "Code Review" and state["review_path"] == f"{spec}/REVIEW.md"
        blocked = client.post("/api/review/implemented", json={"project": pid, "spec": spec})
        assert blocked.status_code == 409 and "H1" in blocked.json()["detail"]
        assert "Code Review" in (sample_project / spec / "spec.md").read_text(encoding="utf-8")
        no_reason = client.post("/api/review/decide", json={"project": pid, "spec": spec, "finding": "H1", "decision": "waive"})
        assert no_reason.status_code == 400 and "reason" in no_reason.json()["detail"]
        fix = client.post("/api/review/decide", json={"project": pid, "spec": spec, "finding": "M1", "decision": "fix"})
        assert fix.status_code == 200 and session.sent == [fix.json()["prompt"]] and "M1 (Medium)" in session.sent[0]
        assert "Fix requested" in review_md.read_text(encoding="utf-8")
        waive = client.post("/api/review/decide", json={"project": pid, "spec": spec, "finding": "H1", "decision": "waive",
                                                        "reason": "owner accepts it for the trial"})
        assert waive.status_code == 200 and "owner accepts it for the trial" in review_md.read_text(encoding="utf-8")
        ok = client.post("/api/review/implemented", json={"project": pid, "spec": spec})
        assert ok.status_code == 200 and ok.json()["spec_status"].startswith("Implemented")


def test_fix_on_busy_agent_leaves_review_unchanged(sample_project, prefs_path):
    spec = spec_folder(sample_project)
    registry, client = desk(sample_project, prefs_path, [])
    pid = registry.selected.id
    registry._sessions[pid] = RecordingSession(busy=True)
    with client:
        busy = client.post("/api/review/decide", json={"project": pid, "spec": spec, "finding": "H1", "decision": "fix"})
        assert busy.status_code == 409 and "press Stop" in busy.json()["detail"]
        assert (sample_project / spec / "REVIEW.md").read_text(encoding="utf-8") == REVIEW


def test_review_refuses_bad_spec_paths_and_missing_review(sample_project, prefs_path):
    spec = spec_folder(sample_project, review="")
    registry, client = desk(sample_project, prefs_path, [])
    pid = registry.selected.id
    with client:
        for bad, code in (("..", 400), ("", 400), ("docs", 404), ("specs/nope", 404)):
            assert client.get(f"/api/review?project={pid}&spec={bad}").status_code == code, bad
        no_review = client.post("/api/review/implemented", json={"project": pid, "spec": spec})
        assert no_review.status_code == 409 and "no REVIEW.md" in no_review.json()["detail"]
        decide = client.post("/api/review/decide", json={"project": pid, "spec": spec, "finding": "H1", "decision": "accept"})
        assert decide.status_code == 404
        extra = client.post("/api/review/run", json={"project": pid, "spec": spec, "force": True})
        assert extra.status_code == 422
        foreign = client.post("/api/review/implemented", json={"project": pid, "spec": spec}, headers={"Origin": "http://evil.example"})
        assert foreign.status_code == 403


# The older REVIEW.md layout: one heading per checklist section with its verdict, findings tagged inline.
SECTIONED = """# spec-900 REVIEW

## Part 2 — Findings

### §1 Structure — fail
- **F1 (high)** Module too big to review. -> TODO

### §2 Code quality — **fail**
- Nothing tagged here.

### §3 Naming — pass-with-followup
- **F2 (low)** Odd name. Also see **F3 (medium)** the duplicate helper.

## Part 3 — Verdict
"""


def test_parse_sectioned_review_with_inline_tags():
    """3.5 real check: a review in the per-section layout was read as 0 findings and didn't block Implemented."""
    found = parse_findings(SECTIONED)
    assert [(f.id, f.severity) for f in found] == [("F1", "High"), ("§2", "High"), ("F2", "Low"), ("F3", "Medium")]
    assert found[2].text == "Odd name. Also see" and found[3].text == "the duplicate helper."
    assert [f.id for f in blockers(found)] == ["F1", "§2"]            # §1 fail is covered by its own F1


def test_sectioned_decisions_written_back():
    text, _ = apply_decision(SECTIONED, "§2", "Waived 2026-12-18: style only")
    text, _ = apply_decision(text, "F3", "Fixed 2026-12-18")
    text, _ = apply_decision(text, "F1", "Accepted 2026-12-18")
    text, _ = apply_decision(text, "F1", "Fixed 2026-12-19: split")     # a second decision replaces the first
    assert "### §2 Code quality — **fail** [Status: Waived 2026-12-18: style only]" in text
    assert "- **F1 (high)** [Status: Fixed 2026-12-19: split] Module too big" in text
    assert "**F2 (low)** Odd name. Also see **F3 (medium)** [Status: Fixed 2026-12-18] the duplicate" in text
    assert blockers(parse_findings(text)) == []
    assert len(parse_findings(text)) == 4
