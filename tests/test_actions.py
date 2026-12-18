"""One-click actions from desk.yaml (R13): `{input}`, `needs_approval`, the routes, the default list."""

import asyncio
from typing import List

import pytest

from product_desk.actions import ActionError, ActionRunner
from product_desk.agent_session import SessionBusy
from product_desk.config import ActionSpec, DeskConfig
from tests.helpers.fake_sdk import delta, init, result
from tests.test_chat_app import BASE, TOKEN, desk, until

ACTIONS = [
    ActionSpec(label="Draft spec", prompt="/prd {input}"),
    ActionSpec(label="Code review", prompt="/code-review"),
    ActionSpec(label="Push branch", prompt="push the current branch", needs_approval=True),
    ActionSpec(label="Braces", prompt="keep {this} and fill {input}"),
]


class RecordingSession:
    def __init__(self, busy: bool = False) -> None:
        self.sent: List[str] = []
        self.busy = busy

    async def send(self, prompt: str) -> None:
        if self.busy:
            raise SessionBusy("a turn is running; press Stop first")
        self.sent.append(prompt)

    async def close(self) -> None:
        pass


def write_actions(root, text):
    path = root / ".desk" / "desk.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_input_is_substituted():
    runner = ActionRunner(ACTIONS)
    assert runner.prompt(0, "Draft spec", "  dark mode toggle ") == "/prd dark mode toggle"
    assert runner.prompt(3, "Braces", "x") == "keep {this} and fill x"
    with pytest.raises(ActionError, match="type the text"):
        runner.prompt(0, "Draft spec", "   ")


def test_needs_approval_asks_first():
    runner, session = ActionRunner(ACTIONS), RecordingSession()
    with pytest.raises(ActionError) as err:
        asyncio.run(runner.run(session, 2, "Push branch"))
    assert err.value.status == 409 and "confirm" in str(err.value)
    assert session.sent == []                                  # nothing reached the agent
    asyncio.run(runner.run(session, 2, "Push branch", confirmed=True))
    assert session.sent == ["push the current branch"]


def test_changed_action_list_is_refused():
    runner = ActionRunner(ACTIONS)
    for action_id, label in ((1, "Draft spec"), (9, "Code review"), (-1, "Braces")):
        with pytest.raises(ActionError, match="actions changed") as err:
            runner.prompt(action_id, label)
        assert err.value.status == 409


def test_listing_marks_input_and_approval():
    out = ActionRunner(ACTIONS).listing()
    assert [(a.id, a.needs_input, a.needs_approval) for a in out[:3]] == [(0, True, False), (1, False, False), (2, False, True)]


def test_default_actions_when_desk_yaml_has_none(tmp_path):
    config = DeskConfig.load(tmp_path)
    assert [(a.label, a.prompt, a.needs_approval) for a in config.actions] == [
        ("Draft spec", "/prd {input}", False),
        ("Code review", "/code-review", False),
        ("Push branch", "push the current branch", True),
    ]
    write_actions(tmp_path, "actions: []\n")
    assert DeskConfig.load(tmp_path).actions == []


def test_action_route_sends_a_chat_turn(sample_project, prefs_path):
    write_actions(sample_project, "actions:\n  - {label: Draft spec, prompt: '/prd {input}'}\n"
                                  "  - {label: Push branch, prompt: push it, needs_approval: true}\n")
    registry, client = desk(sample_project, prefs_path, [[init(), delta("Drafting."), result()],
                                                         [init(), delta("Pushed."), result()]])
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        listed = client.get(f"/api/actions?project={pid}").json()
        assert [(a["label"], a["needs_input"], a["needs_approval"]) for a in listed] == [
            ("Draft spec", True, False), ("Push branch", False, True)]
        empty = client.post("/api/actions/0", json={"project": pid, "label": "Draft spec", "input": ""})
        assert empty.status_code == 400 and "type the text" in empty.json()["detail"]
        sent = client.post("/api/actions/0", json={"project": pid, "label": "Draft spec", "input": "dark mode"})
        assert sent.status_code == 200 and sent.json()["prompt"] == "/prd dark mode"
        assert until(ws, "turn_start")["prompt"] == "/prd dark mode"
        until(ws, "turn_done")
        unconfirmed = client.post("/api/actions/1", json={"project": pid, "label": "Push branch"})
        assert unconfirmed.status_code == 409
        ok = client.post("/api/actions/1", json={"project": pid, "label": "Push branch", "confirmed": True})
        assert ok.status_code == 200
        assert until(ws, "turn_start")["prompt"] == "push it"
        until(ws, "turn_done")


def test_action_route_refuses_busy_and_foreign(sample_project, prefs_path):
    registry, client = desk(sample_project, prefs_path, [])
    pid = registry.selected.id
    registry._sessions[pid] = RecordingSession(busy=True)
    with client:
        busy = client.post("/api/actions/0", json={"project": pid, "label": "Code review"})
        assert busy.status_code == 409 and "press Stop" in busy.json()["detail"]
        assert client.get("/api/actions?project=nope").status_code == 404
        foreign = client.post("/api/actions/0", json={"project": pid, "label": "Code review"},
                              headers={"Origin": "http://evil.example"})
        assert foreign.status_code == 403
        write_actions(sample_project, "actions:\n  - {label: X}\n")             # no prompt
        bad = client.get(f"/api/actions?project={pid}")
        assert bad.status_code == 422 and "actions.0.prompt" in bad.json()["detail"]
