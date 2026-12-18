"""Feedback on document sections: feedback.md format, routes, the revise prompt (spec-002 R5-R8)."""

from datetime import datetime

import pytest
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.feedback import FEEDBACK_NAME, FeedbackStore, revise_note
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from tests.helpers.fake_sdk import delta, init, result
from tests.test_chat_app import TOKEN as CHAT_TOKEN, desk as chat_desk, until

TOKEN = "test-token"
BASE = "http://127.0.0.1:8765"
NOW = datetime(2026, 12, 18, 14, 3)


@pytest.fixture
def registry(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    return registry


def client(registry):
    return TestClient(create_app(registry, TOKEN), base_url=BASE, client=("127.0.0.1", 50000))


def test_entry_appended(tmp_path):
    store = FeedbackStore(tmp_path)
    first = store.append("like", "specs/001-alpha/spec.md#objective", "1. Objective", now=NOW)
    store.append("question", "specs/001-alpha/spec.md#plan", "3. Plan", "Why polling?", now=NOW)
    text = (tmp_path / FEEDBACK_NAME).read_text(encoding="utf-8")
    assert text.startswith("# Feedback\n")
    assert f"### {first.id} | 2026-12-18 14:03 | like | specs/001-alpha/spec.md#objective\nSection: 1. Objective\nStatus: open\n" in text
    assert text.index("| like |") < text.index("| question |")                  # newest last
    assert "> Why polling?" in text
    assert [e.kind for e in store.entries()] == ["like", "question"]


def test_format_roundtrip(tmp_path):
    store = FeedbackStore(tmp_path)
    note = "Two lines,\n### not a heading | café שלום"
    e = store.append("dislike", "a.md#x", "Head | with bar", note, now=NOW)
    [back] = store.entries()
    assert back == e
    assert back.text == note and back.heading == "Head / with bar"             # a bar can't break the header line
    assert back.file == "a.md" and back.anchor == "x"
    raw = (tmp_path / FEEDBACK_NAME).read_bytes()
    assert b"\r\n" not in raw and "שלום".encode("utf-8") in raw                # UTF-8, LF, on Windows too
    assert len(store.entries()) == 1                                           # the quoted "###" didn't start an entry


def test_note_is_optional_and_capped(tmp_path):
    store = FeedbackStore(tmp_path)
    e = store.append("like", "a.md", now=NOW)
    assert e.text == "" and e.anchor == ""
    long = store.append("question", "a.md#y", text="x" * 2000, now=NOW)
    assert len(long.text) == 500


def test_remove_keeps_everything_else(tmp_path):
    store = FeedbackStore(tmp_path)
    a = store.append("like", "a.md#1", now=NOW)
    b = store.append("dislike", "a.md#2", "Two", "too long", now=NOW)
    c = store.append("question", "a.md#3", now=NOW)
    path = tmp_path / FEEDBACK_NAME
    # The agent marks the first one done and adds a line of its own: both survive removing the second.
    text = path.read_text(encoding="utf-8")
    head = f"### {a.id} | 2026-12-18 14:03 | like | a.md#1\nStatus: open\n"
    assert head in text
    path.write_text(text.replace(head, head.replace("Status: open", "Status: done - kept it\nAgent note: kept.")),
                    encoding="utf-8", newline="\n")
    store.remove(b.id)
    text = path.read_text(encoding="utf-8")
    assert b.id not in text and "too long" not in text
    assert [e.id for e in store.entries()] == [a.id, c.id]
    assert "Agent note: kept." in text and text.startswith("# Feedback\n")
    assert store.entries()[0].status == "done - kept it"


def test_answer_appended(tmp_path):
    store = FeedbackStore(tmp_path)
    q = store.append("question", "a.md#plan", "Plan", "Why?", now=NOW)
    assert [e.id for e in store.open_questions()] == [q.id]
    store.add_answer(q.id, "architect", "Polling is outbound only.")
    [e] = store.entries()
    assert e.answer == "(architect) Polling is outbound only." and e.text == "Why?"


def test_revise_prompt_includes_feedback(sample_project, prefs_path):
    """An Edit turn names the folder's feedback.md and how to mark entries done (R8); Ask turns don't."""
    spec = sample_project / "specs" / "001-alpha" / "spec.md"
    assert revise_note(sample_project, spec) == ""
    FeedbackStore(spec.parent).append("dislike", "specs/001-alpha/spec.md#plan", "Plan", "Too vague", now=NOW)
    assert "specs/001-alpha/feedback.md" in revise_note(sample_project, spec)
    registry, c = chat_desk(sample_project, prefs_path, [[init(), delta("ok"), result()], [init(), delta("ok"), result()]])
    target = {"file": "specs/001-alpha/spec.md", "heading": "Plan", "kind": "heading", "text": "Plan"}
    with c, c.websocket_connect(f"ws://127.0.0.1:8765/ws/{registry.selected.id}?t={CHAT_TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "ask", "mode": "edit", "words": "tighten it", "target": target})
        prompt = until(ws, "turn_start")["prompt"]
        assert "Owner feedback on this folder is in specs/001-alpha/feedback.md" in prompt
        assert "Status: done - <what changed>" in prompt
        until(ws, "turn_done")
        ws.send_json({"type": "ask", "mode": "ask", "words": "why?", "target": target})
        assert "feedback.md" not in until(ws, "turn_start")["prompt"]
        until(ws, "turn_done")


def test_routes_add_list_remove(registry):
    pid = registry.selected.id
    root = registry.selected.root
    html = root / "specs" / "001-alpha" / "spec.html"
    html.write_text("<html><body><h2 id='req'>Req</h2></body></html>", encoding="utf-8")
    before = html.read_bytes()
    c = client(registry)
    r = c.post("/api/feedback", json={"project": pid, "path": "specs/001-alpha/spec.html", "kind": "dislike",
                                      "anchor": "req", "heading": "Req", "text": "unclear"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["file"] == "specs/001-alpha/feedback.md"
    [e] = body["entries"]
    assert e["target"] == "specs/001-alpha/spec.md#req"                        # the .md source, which the agent edits
    assert (root / "specs" / "001-alpha" / FEEDBACK_NAME).is_file() and html.read_bytes() == before
    # Feedback on another document in the same folder isn't listed for this one.
    FeedbackStore(html.parent).append("like", "specs/001-alpha/other.md#x", now=NOW)
    listed = c.get(f"/api/feedback?project={pid}&path=specs/001-alpha/spec.html").json()["entries"]
    assert [x["id"] for x in listed] == [e["id"]]
    assert c.delete(f"/api/feedback/{e['id']}?project={pid}&path=specs/001-alpha/spec.html").json()["entries"] == []
    assert c.delete(f"/api/feedback/{e['id']}?project={pid}&path=specs/001-alpha/spec.html").status_code == 404


def test_routes_refuse_bad_input(registry):
    pid = registry.selected.id
    c = client(registry)
    ok = {"project": pid, "path": "TODO.md", "kind": "like"}
    assert c.post("/api/feedback", json=ok).status_code == 200
    assert c.post("/api/feedback", json={**ok, "kind": "love"}).status_code == 422
    assert c.post("/api/feedback", json={**ok, "path": "../outside.md"}).status_code == 400
    assert c.post("/api/feedback", json={**ok, "path": "feedback.md"}).status_code == 400   # no feedback on feedback
    assert c.post("/api/feedback", json={**ok, "project": "nope"}).status_code == 404
    assert c.post("/api/feedback", json={**ok, "extra": 1}).status_code == 422
    # A document frame has an opaque origin ("null"): the guard refuses it, so only the desk page can write.
    r = c.post("/api/feedback", json=ok, headers={"Origin": "null"})
    assert r.status_code == 403
    assert len(FeedbackStore(registry.selected.root).entries()) == 1


def test_feedback_buttons_injected_into_html(registry):
    (registry.selected.root / "page.html").write_text("<html><body><h2>Hi</h2></body></html>", encoding="utf-8")
    body = client(registry).get(f"/doc/{registry.selected.id}/page.html").text
    assert "deskFeedback" in body and "deskAsk" in body and body.index("deskFeedback") < body.index("</body>")
