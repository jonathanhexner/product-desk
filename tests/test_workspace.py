"""spec-009 the owner's workspace: needs-you notices, the project timeline, persona opinions, notes, feature chat."""

import asyncio
import json

import pytest
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from product_desk.status import NextStep
from product_desk.workspace import (INBOX, NoteStore, OpinionRunner, OpinionStore, ask_kind, feature_context,
                                    notices, timeline)

TOKEN = "test-token"


@pytest.fixture
def registry(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    return registry


@pytest.fixture
def client(registry):
    return TestClient(create_app(registry, TOKEN), base_url="http://127.0.0.1:8765", client=("127.0.0.1", 50000))


@pytest.mark.parametrize("what,kind", [("Try a search on your phone", "try"), ("Look at the screenshots", "look"),
                                       ("OK to merge PR #4", "merge"), ("Approve the PRD", "prd"),
                                       ("I'm stuck on the login", "stuck"), ("Pick a colour", "decision"),
                                       ("Pay the bill", "other")])
def test_ask_kind_guesses_from_words(what, kind):
    assert ask_kind(NextStep(who="you", what=what)) == kind


def test_ask_kind_prefers_the_agents_own():
    assert ask_kind(NextStep(who="you", what="Look at it", ask="merge")) == "merge"


def test_notices_are_open_decisions_and_you_steps_due_now(registry):
    got = notices(registry)
    assert [(n.kind, n.title) for n in got] == [("decision", "Show results as you type?"),
                                               ("decision", "Keep searches in history?"),
                                               ("look", "Look at the screenshots of the results list")]
    assert all(n.feature == "002-search" and n.project_name == "Sample" for n in got)


def test_answered_decision_leaves_the_notices(registry, sample_project):
    (sample_project / ".desk/status/002-search.answers.json").write_text(json.dumps({"d1": {"choice": "live"}}), encoding="utf-8")
    assert "Show results as you type?" not in [n.title for n in notices(registry)]


def test_timeline_has_in_flight_upcoming_and_past_by_day(registry):
    t = timeline(registry, registry.selected)
    assert t.needs_you == 3
    f = t.in_flight[0]
    assert f.title == "Search the notes" and f.steps_left == 4 and f.waiting == 2
    assert [(u.who, u.what) for u in t.upcoming] == [("claude", "Phone layout of the results"),
                                                    ("you", "Try a search on your phone")]
    by_day = {d.date: [(i.kind, i.text) for i in d.items] for d in t.past}
    assert by_day["2026-12-20"] == [("shot", "Results list at phone width")]
    assert by_day["2026-12-19"] == [("event", "Notes indexed")]
    assert [d.date for d in t.past] == sorted([d.date for d in t.past], reverse=True)


def test_opinions_stale_until_every_persona_wrote_for_this_step(tmp_path):
    store = OpinionStore(tmp_path)
    assert store.stale("f1", 3, ["ceo", "qa"])
    store.put("f1", "ceo", {"verdict": "Like", "step": 3})
    assert store.stale("f1", 3, ["ceo", "qa"])
    store.put("f1", "qa", {"verdict": "Concerns", "step": 3})
    assert not store.stale("f1", 3, ["ceo", "qa"]) and store.stale("f1", 4, ["ceo", "qa"])


def test_note_saved_and_queued_in_the_inbox(tmp_path):
    NoteStore(tmp_path).add("002-search", "the  mock needs a  back button", "mock")
    assert NoteStore(tmp_path).all("002-search")[0]["text"] == "the mock needs a back button"
    assert "(note on 002-search · mock) the mock needs a back button" in (tmp_path / INBOX).read_text(encoding="utf-8")


def test_bad_feature_id_is_refused(tmp_path):
    with pytest.raises(ValueError):
        NoteStore(tmp_path).add("../x", "hi")


def test_feature_context_names_the_papers(registry):
    text = feature_context(registry.selected, "002-search")
    assert "feature 002-search \"Search the notes\"" in text and "PRD: specs/002-beta/spec.md" in text
    assert "flow docs/search-flow.md" in text and ".desk/opinions/002-search.json" in text


class FakeService:
    def __init__(self, project, emit):
        self.emit = emit
        self.calls = []

    async def run(self, personas, target, question, run_id, about=""):
        self.calls.append((target.file, question))
        for p in personas:
            await self.emit({"type": "persona_answer", "role": p.role, "label": p.label, "status": "answered",
                             "text": "Verdict: Like", "verdict": "Like", "why": "fine", "likes": [], "concerns": [],
                             "questions": []})
        return {"spent_usd": 0}


def test_runner_refreshes_due_feature_and_saves_each_opinion(registry, sample_project):
    made, events = [], []

    def factory(project, emit):
        made.append(FakeService(project, emit))
        return made[-1]

    async def project_emit(event):
        events.append(event)

    runner = OpinionRunner(registry, lambda p: project_emit, lambda p: (lambda path: None), service_factory=factory)
    assert runner.due(registry.selected) == ["002-search"]
    asyncio.run(runner.tick())
    target, question = made[0].calls[0]
    assert target == "specs/002-beta/spec.md" and "Code reviewed" in question
    saved = OpinionStore(sample_project).all("002-search")
    assert set(saved) == {"ceo", "user", "product-designer", "architect", "qa", "ui-expert", "data-engineer"}
    assert saved["ceo"]["step"] == 4 and saved["ceo"]["why"] == "fine"
    assert runner.due(registry.selected) == [] and events[0] == {"type": "opinion", "feature": "002-search", "role": "ceo"}


def test_manual_opinions_never_run_by_themselves(registry, sample_project):
    cfg = sample_project / ".desk/desk.yaml"
    cfg.write_text(cfg.read_text(encoding="utf-8") + "\nopinions: manual\n", encoding="utf-8")
    runner = OpinionRunner(registry, lambda p: None, lambda p: None, service_factory=lambda p, e: None)
    assert runner.due(registry.reload(registry.selected.id)) == []


def test_routes_notices_timeline_opinions_notes(client, registry, sample_project):
    pid = registry.selected.id
    assert len(client.get("/api/notices").json()["notices"]) == 3
    t = client.get("/api/timeline", params={"project": pid}).json()
    assert t["name"] == "Sample" and t["in_flight"][0]["feature"] == "002-search"
    op = client.get("/api/opinions/002-search", params={"project": pid}).json()
    assert op["opinions"] == {} and op["personas"][0] == {"role": "ceo", "label": "CEO"}
    r = client.post("/api/notes/002-search", json={"project": pid, "text": "nice", "about": "flow"})
    assert r.status_code == 200 and r.json()["notes"][0]["about"] == "flow"
    assert client.get("/api/notes/002-search", params={"project": pid}).json()["notes"][0]["text"] == "nice"
    assert client.post("/api/notes/..bad", json={"project": pid, "text": "x"}).status_code in (400, 404)


def test_papers_fall_back_to_prd_folder_and_views_index(registry, sample_project):
    from product_desk.status import StatusStore
    from product_desk.workspace import feature_papers
    (sample_project / "arch").mkdir()
    (sample_project / "arch" / "views.yaml").write_text(
        "modules: []\nviews:\n"
        "  - {id: sys, title: System, kind: system, file: arch/system.md}\n"
        "  - {id: fl, title: Search flow, kind: flow, file: arch/flow.md, features: ['002']}\n"
        "  - {id: other, title: Other flow, kind: flow, file: arch/other.md}\n", encoding="utf-8")
    status_file = sample_project / ".desk/status/002-search.json"
    data = json.loads(status_file.read_text(encoding="utf-8"))
    data.pop("prd"); data.pop("views")
    status_file.write_text(json.dumps(data), encoding="utf-8")
    s = StatusStore(sample_project, ".desk/status").load("002-search")
    papers = feature_papers(registry.selected, s, "002-search")
    assert papers["prd"] == "specs/002-beta/spec.md"
    assert [(v["file"], v["new"]) for v in papers["views"]] == [("arch/flow.md", True), ("arch/system.md", False)]


def test_listed_views_win_and_project_system_view_is_added(registry):
    from product_desk.status import StatusStore
    from product_desk.workspace import feature_papers
    s = StatusStore(registry.selected.root, ".desk/status").load("002-search")
    papers = feature_papers(registry.selected, s, "002-search")
    assert papers["prd"] == "specs/002-beta/spec.md"
    assert [v["file"] for v in papers["views"]] == ["docs/search-flow.md", "README.md"]


def test_feature_chat_message_starts_with_the_feature_context(registry):
    sent = []

    class Session:
        async def send(self, text, read_only=False):
            sent.append(text)

    registry.session_for = lambda pid: Session()
    app = create_app(registry, TOKEN)
    c = TestClient(app, base_url="http://127.0.0.1:8765", client=("127.0.0.1", 50000))
    with c:
        with c.websocket_connect(f"ws://127.0.0.1:8765/ws/{registry.selected.id}?t={TOKEN}") as ws:
            ws.receive_json()
            ws.send_json({"type": "prompt", "text": "is 30 days too short?", "about": "002-search"})
            ws.send_json({"type": "prompt", "text": "plain"})
            import time
            for _ in range(50):
                if len(sent) == 2:
                    break
                time.sleep(0.05)
    assert sent[0].startswith("[This message is about feature 002-search") and sent[0].endswith("is 30 days too short?")
    assert sent[1] == "plain"


def test_link_views_kept_and_bad_entries_dropped(sample_project):
    from product_desk.status import StatusStore
    path = sample_project / ".desk/status/002-search.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["views"] = [{"label": "Phone test guide", "href": "https://claude.ai/artifact/x"}, {"kind": "flow"},
                     {"kind": "flow", "file": "docs/search-flow.md"},
                     {"title": "Brief", "file": "https://claude.ai/artifact/y"}]
    data["shots"] = [{"caption": "no file"}]
    path.write_text(json.dumps(data), encoding="utf-8")
    s = StatusStore(sample_project, ".desk/status").load("002-search")
    assert [(v.title, v.href, v.file) for v in s.views] == [("Phone test guide", "https://claude.ai/artifact/x", ""),
                                                           ("", "", "docs/search-flow.md"),
                                                           ("Brief", "https://claude.ai/artifact/y", "")]
    assert s.shots == [] and s.title == "Search the notes"


PRD = """# PRD 7 — Faster search

## Purpose
Search must answer in under a second on the phone.

## How it works
```mermaid
flowchart LR
  A --> B
```
- An index is built at save time,
  so a search reads one file.
- Results come back ranked.

### User impact
Typing shows results as you go.
"""


def test_prd_sections_skip_code_and_join_wrapped_bullets():
    from product_desk.workspace import prd_sections
    got = prd_sections(PRD)
    assert got["problem"]["text"] == "Search must answer in under a second on the phone."
    assert got["background"]["bullets"] == ["An index is built at save time, so a search reads one file.",
                                            "Results come back ranked."]
    assert got["product"]["text"] == "Typing shows results as you go."


def test_brief_filled_from_prd_until_the_agent_writes_one(registry, sample_project):
    from product_desk.status import StatusStore
    from product_desk.workspace import feature_brief, feature_papers
    (sample_project / "specs/002-beta/spec.md").write_text(PRD, encoding="utf-8")
    s = StatusStore(sample_project, ".desk/status").load("002-search")
    b = feature_brief(registry.selected, s, feature_papers(registry.selected, s, "002-search"))
    assert b["problem"].startswith("Search must answer") and len(b["background"]) == 2
    assert b["context"][0] == {"label": "PRD", "file": "specs/002-beta/spec.md", "href": ""}
    assert b["key_view"] == "docs/search-flow.md" and b["filled_from_prd"] == ["problem", "background", "impact"]

    path = sample_project / ".desk/status/002-search.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["brief"] = {"ask": "Pick live search?", "problem": "Search is slow.", "numbers": [{"label": "p95", "value": "2.4 s"}]}
    data["decisions"][0]["options"][0]["implications"] = ["More load on the PC"]
    path.write_text(json.dumps(data), encoding="utf-8")
    s = StatusStore(sample_project, ".desk/status").load("002-search")
    b = feature_brief(registry.selected, s, feature_papers(registry.selected, s, "002-search"))
    assert b["ask"] == "Pick live search?" and b["problem"] == "Search is slow." and b["numbers"][0]["value"] == "2.4 s"
    assert "problem" not in b["filled_from_prd"] and s.decisions[0].options[0].implications == ["More load on the PC"]


def test_bad_brief_is_dropped_not_the_page(sample_project):
    from product_desk.status import StatusStore
    path = sample_project / ".desk/status/002-search.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["brief"] = {"numbers": "lots"}
    path.write_text(json.dumps(data), encoding="utf-8")
    s = StatusStore(sample_project, ".desk/status").load("002-search")
    assert s.brief is None and s.title == "Search the notes"
