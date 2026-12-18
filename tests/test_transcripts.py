"""Session list per project and continuing a session after a restart (spec-001 R12)."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from product_desk import transcripts
from product_desk.agent_session import AgentSession
from product_desk.transcripts import MAX_SESSIONS, TranscriptStore, make_title, past_messages
from tests.helpers.fake_sdk import FakeClient, ask_tool, delta, init, result, wait_interrupt
from tests.test_chat_app import BASE, TOKEN, desk, until


def sessions_dir(prefs_path):
    return prefs_path.parent / "sessions"


def msg(role, content):
    return SimpleNamespace(type=role, message={"role": role, "content": content})


# --- the index ------------------------------------------------------------------

def test_store_roundtrip_newest_first(tmp_path):
    store = TranscriptStore(tmp_path)
    store.add("proj-1", "a", "first question")
    store.add("proj-1", "b", "second question")
    assert [e.id for e in store.sessions("proj-1")] == ["b", "a"]
    again = store.add("proj-1", "a", "a different later prompt")
    assert again.title == "first question"                        # a session keeps its first title
    assert [e.id for e in TranscriptStore(tmp_path).sessions("proj-1")] == ["a", "b"]
    assert store.sessions("proj-2") == []                         # projects never mix
    assert store.get("proj-1", "b").title == "second question" and store.get("proj-1", "zz") is None


def test_store_broken_file_reads_empty(tmp_path):
    (tmp_path / "proj-1.json").write_text("{not json", encoding="utf-8")
    store = TranscriptStore(tmp_path)
    assert store.sessions("proj-1") == []
    store.add("proj-1", "a", "hi")
    assert json.loads((tmp_path / "proj-1.json").read_text(encoding="utf-8"))["sessions"][0]["id"] == "a"


def test_store_refuses_odd_ids(tmp_path):
    store = TranscriptStore(tmp_path)
    with pytest.raises(ValueError):
        store.add("proj-1", "--dangerous flag", "x")
    with pytest.raises(ValueError):
        store.sessions("../escape")


def test_store_keeps_a_bounded_list(tmp_path):
    store = TranscriptStore(tmp_path)
    raw = {"sessions": [{"id": f"s{i}", "title": "t", "started": f"2026-01-01T00:00:{i % 60:02d}+00:00",
                         "updated": f"2026-01-{1 + i // 60:02d}T00:00:{i % 60:02d}+00:00"} for i in range(MAX_SESSIONS)]}
    (tmp_path / "p.json").write_text(json.dumps(raw), encoding="utf-8")
    store.add("p", "newest", "x")
    ids = [e.id for e in store.sessions("p")]
    assert len(ids) == MAX_SESSIONS and ids[0] == "newest" and "s0" not in ids


def test_title_is_one_short_line():
    assert make_title("  fix\nthe   TODO  ") == "fix the TODO"
    long = make_title("word " * 100)
    assert len(long) <= 80 and long.endswith("...")


def test_past_messages_keep_text_only():
    messages = [
        msg("user", "tidy the TODO"),
        msg("assistant", [{"type": "text", "text": "Reading it."}, {"type": "tool_use", "id": "t", "name": "Read", "input": {}}]),
        msg("user", [{"type": "tool_result", "tool_use_id": "t", "content": "file body"}]),
        msg("assistant", [{"type": "text", "text": "Done."}]),
    ]
    assert past_messages(messages) == [{"role": "user", "text": "tidy the TODO"},
                                       {"role": "assistant", "text": "Reading it.\nDone."}]
    assert len(past_messages([msg("user", f"q{i}") if i % 2 else msg("assistant", f"a{i}") for i in range(100)], limit=10)) == 10


# --- the agent session ------------------------------------------------------------

def test_session_records_first_prompt_and_resumes(tmp_path):
    async def run():
        seen = []
        scripts = [[init(session_id="s-9"), delta("hi"), result()]]
        session = AgentSession(tmp_path, "p", lambda e: asyncio.sleep(0), client_factory=FakeClient.factory(scripts))
        session.on_session = lambda sid, title: seen.append((sid, title))
        await session.send("plan the release")
        for _ in range(50):
            if session.state == "idle":
                break
            await asyncio.sleep(0.01)
        assert seen == [("s-9", "plan the release")]
        await session.resume("s-old", "earlier work")
        assert session.session_id == "s-old" and session.title == "earlier work" and session._client is None
        assert session.options(resume=session.session_id).resume == "s-old"
        await session.resume(None)
        assert session.session_id is None and session.title == ""
        await session.close()
    asyncio.run(run())


# --- over HTTP and the socket -------------------------------------------------------

def test_resume_after_restart(sample_project, prefs_path, monkeypatch):
    """Day 1: a chat is recorded. The desk restarts. Day 2: the owner lists it, opens it, and continues it."""
    registry, client = desk(sample_project, prefs_path, [[init(session_id="s-day1"), delta("Plan ready."), result(session_id="s-day1")]])
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "prompt", "text": "plan the release"})
        until(ws, "turn_done")
    assert [e.id for e in TranscriptStore(sessions_dir(prefs_path)).sessions(pid)] == ["s-day1"]

    # restart: a new registry and app on the same prefs, no session in memory
    monkeypatch.setattr(transcripts, "sdk_messages", lambda sid, root: [msg("user", "plan the release"),
                                                                       msg("assistant", [{"type": "text", "text": "Plan ready."}])])
    FakeClient.instances.clear()
    registry, client = desk(sample_project, prefs_path, [[init(session_id="s-day1"), delta("Step 2."), result(session_id="s-day1")]])
    with client:
        listed = client.get(f"/api/sessions?project={pid}").json()
        assert listed["current"] is None and listed["state"] == "idle"
        assert [(s["id"], s["title"]) for s in listed["sessions"]] == [("s-day1", "plan the release")]
        with client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
            until(ws, "hello")
            assert client.post(f"/api/projects/{pid}/sessions/s-day1/resume").json() == {"ok": True, "session_id": "s-day1"}
            switched = until(ws, "session_switched")
            assert switched["history"] == [{"role": "user", "text": "plan the release"}, {"role": "assistant", "text": "Plan ready."}]
            assert "Continuing: plan the release" in switched["note"]
            with client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as again:   # a page that reloads
                until(again, "hello")
                assert again.receive_json()["type"] == "session_switched"     # the switch, not the chat before it
            ws.send_json({"type": "prompt", "text": "next step"})
            assert until(ws, "text")["text"] == "Step 2."
            until(ws, "turn_done")
        assert FakeClient.instances[-1].options.resume == "s-day1"    # continued through the SDK's resume
        assert client.get(f"/api/sessions?project={pid}").json()["current"] == "s-day1"


def test_new_conversation_and_refusals(sample_project, prefs_path, monkeypatch):
    monkeypatch.setattr(transcripts, "sdk_messages", lambda sid, root: (_ for _ in ()).throw(FileNotFoundError(sid)))
    TranscriptStore(sessions_dir(prefs_path)).add("x", "unused", "other project")
    FakeClient.instances.clear()
    registry, client = desk(sample_project, prefs_path, [[init(session_id="s-a"), ask_tool("Bash", command="make"), wait_interrupt, result(session_id="s-a")],
                                                         [init(session_id="s-b"), delta("fresh"), result(session_id="s-b")]])
    pid = registry.selected.id
    TranscriptStore(sessions_dir(prefs_path)).add(pid, "s-old", "earlier work")
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        assert client.post(f"/api/projects/{pid}/sessions/unknown/resume").status_code == 404
        assert client.post(f"/api/projects/{pid}/sessions/unused/resume").status_code == 404   # another project's
        assert client.post("/api/projects/nope/sessions/new").status_code == 404
        ws.send_json({"type": "prompt", "text": "build"})
        until(ws, "approval")
        busy = client.post(f"/api/projects/{pid}/sessions/s-old/resume")
        assert busy.status_code == 409 and "Stop" in busy.json()["detail"]
        ws.send_json({"type": "stop"})
        until(ws, "turn_done")
        # a transcript the SDK can't read still continues; the page says why it shows nothing
        assert client.post(f"/api/projects/{pid}/sessions/s-old/resume").status_code == 200
        switched = until(ws, "session_switched")
        assert switched["history"] == [] and "can't be shown" in switched["note"]
        assert client.post(f"/api/projects/{pid}/sessions/new").json() == {"ok": True, "session_id": None}
        assert until(ws, "session_switched")["note"] == "New conversation."
        ws.send_json({"type": "prompt", "text": "start over"})
        until(ws, "turn_done")
    assert FakeClient.instances[-1].options.resume is None
    ids = [e.id for e in TranscriptStore(sessions_dir(prefs_path)).sessions(pid)]
    assert ids[0] == "s-b" and set(ids) == {"s-a", "s-b", "s-old"}


def test_list_unknown_project(sample_project, prefs_path):
    _registry, client = desk(sample_project, prefs_path, [])
    with client:
        assert client.get("/api/sessions?project=nope").status_code == 404
