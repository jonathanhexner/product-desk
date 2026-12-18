import asyncio
import os

import pytest

from product_desk.agent_session import AgentSession, SessionBusy
from product_desk.permissions import DeskPermissionError
from product_desk.watcher import FileWatcher
from tests.helpers.fake_sdk import FakeClient, ask_tool, delta, init, result, tool_result, tool_use, wait_interrupt


def run(coro):
    return asyncio.run(coro)


def session(tmp_path, scripts, events, **kw):
    async def emit(e):
        events.append(e)
    return AgentSession(tmp_path, "Proj", emit, client_factory=FakeClient.factory(scripts), **kw)


async def until(events, kind, timeout=3):
    for _ in range(int(timeout / 0.01)):
        if any(e["type"] == kind for e in events):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"no {kind} event in {[e['type'] for e in events]}")


def test_options_use_project(tmp_path):
    s = session(tmp_path, [], [])
    o = s.options(resume="abc")
    assert o.cwd == str(tmp_path) and o.setting_sources == ["user", "project", "local"]
    assert o.include_partial_messages and o.resume == "abc" and o.permission_mode == "default"
    assert o.can_use_tool == s.broker.ask
    assert set(o.hooks) == {"PreToolUse", "PostToolUse", "PostToolUseFailure"}
    assert s.broker.git_guard in o.hooks["PreToolUse"][0].hooks
    writes = next(m for m in o.hooks["PreToolUse"] if "Write" in (m.matcher or ""))
    assert s.broker.ask_turn_guard in writes.hooks          # spec-003 L5: Ask turns can't write, even if rules allow


def test_bypass_mode_refused_by_session(tmp_path):
    with pytest.raises(DeskPermissionError):
        session(tmp_path, [], [], permission_mode="bypassPermissions")


def test_events_from_fake_client(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), delta("Hel"), delta("lo"), tool_use("t1", "Read", file_path="README.md"),
                                tool_result("t1"), tool_use("t2", "Bash", command="ls", description="list"),
                                tool_result("t2", error=True), result()]], events)
        await s.send("hi")
        await until(events, "turn_done")
        assert s.session_id == "s-1" and s.state == "idle"
    run(go())
    kinds = [(e["type"], e.get("text") or e.get("state") or "") for e in events]
    assert kinds == [("turn_start", ""), ("session", ""), ("text", "Hel"), ("text", "lo"), ("tool", "running"),
                     ("tool", "done"), ("tool", "running"), ("tool", "failed"), ("turn_done", "")]
    assert events[4]["name"] == "Read" and events[4]["target"] == "README.md"


def test_turn_summary_has_cost(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), tool_use("t1", "Read", file_path="a"), tool_result("t1"), result(cost=0.12)]], events)
        await s.send("hi")
        await until(events, "turn_done")
    run(go())
    done = events[-1]
    # 1,000 + 9,000 tokens of the last call over a 100,000 window; the turn total (99,999) is not used.
    assert done["cost_usd"] == 0.12 and done["context_pct"] == 10.0 and done["estimate"] is True


def test_interrupt_drains_old_output(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), delta("old 1"), wait_interrupt, delta("old 2"), result()],
                               [delta("new"), result()]], events)
        await s.send("long job")
        await until(events, "text")
        await s.interrupt()
        await until(events, "turn_done")
        assert events[-1]["stopped"] is True
        events.clear()
        await s.send("next")
        await until(events, "turn_done")
    run(go())
    assert [e.get("text") for e in events if e["type"] == "text"] == ["new"]


def test_send_while_running_is_refused(tmp_path):
    async def go():
        s = session(tmp_path, [[init(), wait_interrupt, result()]], [])
        await s.send("one")
        with pytest.raises(SessionBusy):
            await s.send("two")
    run(go())


def test_api_key_removed_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "tok")

    async def go():
        s = session(tmp_path, [[init(), result()]], [])
        await s.send("hi")
    run(go())
    assert "ANTHROPIC_API_KEY" not in os.environ and "ANTHROPIC_AUTH_TOKEN" not in os.environ


def test_other_credential_source_warns(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(source="ANTHROPIC_API_KEY"), result()]], events)
        await s.send("hi")
        await until(events, "turn_done")
    run(go())
    assert any(e["type"] == "warning" and "ANTHROPIC_API_KEY" in e["message"] for e in events)


def test_agent_start_failure_is_plain(tmp_path):
    from claude_agent_sdk import CLINotFoundError
    events = []

    async def emit(e):
        events.append(e)

    async def go():
        s = AgentSession(tmp_path, "P", emit, client_factory=FakeClient.factory([], fail_connect=CLINotFoundError("no cli")))
        await s.send("hi")
        assert s.state == "idle"
    run(go())
    assert events == [{"type": "error", "message": "Claude Code was not found on this PC. Install it, then press Retry.", "retry": True}]


def test_process_death_mid_turn_then_retry_resumes(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), delta("part"), RuntimeError("exit code 1")], [init(), delta("again"), result()]], events)
        await s.send("job")
        await until(events, "error")
        assert events[-1]["message"] == "The agent stopped: exit code 1" and events[-1]["retry"]
        await s.retry()
        await until(events, "turn_done")
        assert FakeClient.instances[-1].options.resume == "s-1"       # continues the same conversation
        assert FakeClient.instances[-1].prompts == ["job"]
    run(go())


def test_approval_event_and_answer(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), ask_tool("Write", file_path="a.md", content="x\ny"), result()]], events)
        await s.send("write it")
        await until(events, "approval")
        card = next(e for e in events if e["type"] == "approval")
        assert (card["tool_name"], card["target"], card["summary"]) == ("Write", "a.md", "2 lines")
        assert s.pending_count() == 1
        assert s.broker.answer(card["request_id"], True)
        await until(events, "turn_done")
    run(go())
    assert any(e.get("text") == "decision=allow" for e in events)
    card = next(e for e in events if e["type"] == "approval")
    assert {"type": "approval_done", "request_id": card["request_id"], "allowed": True} in events


def test_edit_and_bash_hooks_feed_watcher(tmp_path):
    (tmp_path / "a.md").write_text("x", encoding="utf-8")
    watcher = FileWatcher(tmp_path, ["a.md"])
    s = session(tmp_path, [], [], watcher=watcher)

    async def go():
        await s._own_edit({"tool_input": {"file_path": "a.md"}}, None, None)
        assert (tmp_path / "a.md").resolve() in watcher._own
        await s._bash_started({}, None, None)
        assert watcher._bash_calls == 1
        await s._bash_finished({}, None, None)
        assert watcher._bash_calls == 0
    run(go())


def test_turn_cost_is_the_difference_of_session_totals(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), result(cost=0.15)], [init(), result(cost=0.19)]], events)
        await s.send("one")
        await until(events, "turn_done")
        events.clear()
        await s.send("two")
        await until(events, "turn_done")
    run(go())
    done = events[-1]
    assert round(done["cost_usd"], 4) == 0.04 and done["session_cost_usd"] == 0.19


def test_paths_shown_relative_to_project(tmp_path):
    events = []

    async def go():
        s = session(tmp_path, [[init(), tool_use("t1", "Read", file_path=str(tmp_path / "docs" / "a.md")),
                                tool_use("t2", "Read", file_path="C:/elsewhere/b.md"), result()]], events)
        await s.send("hi")
        await until(events, "turn_done")
    run(go())
    assert [e["target"] for e in events if e["type"] == "tool"] == ["docs/a.md", "C:/elsewhere/b.md"]
