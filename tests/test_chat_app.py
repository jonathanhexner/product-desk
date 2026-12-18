"""Chat over the project WebSocket with a fake SDK client (R8-R11)."""

import asyncio

from claude_agent_sdk import CLINotFoundError
from starlette.testclient import TestClient

from product_desk.agent_session import AgentSession
from product_desk.app import create_app
from product_desk.channels.base import ChannelReply
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from tests.helpers.fake_sdk import FakeClient, ask_tool, delta, init, result

TOKEN = "t"
BASE = "http://127.0.0.1:8765"


def desk(sample_project, prefs_path, scripts, fail=None, channel=None):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    app_box = {}

    def factory(project):
        hub = app_box["app"].state.hubs[project.id]
        return AgentSession(project.root, project.name, hub.emit, watcher=hub.watcher,
                            client_factory=FakeClient.factory(scripts, fail))
    app = create_app(registry, TOKEN, channel=channel, session_factory=factory)
    app_box["app"] = app.app                    # the FastAPI app inside the LocalOnly guard
    return registry, TestClient(app, base_url=BASE, client=("127.0.0.1", 50000))


def until(ws, kind, limit=50):
    seen = []
    for _ in range(limit):
        m = ws.receive_json()
        if m["type"] == kind:
            return m
        seen.append(m["type"])
    raise AssertionError(f"no {kind} in {seen}")


def test_prompt_streams_and_approval_from_page(sample_project, prefs_path):
    registry, client = desk(sample_project, prefs_path, [[init(), delta("Sure."), ask_tool("Edit", file_path="TODO.md", new_string="x"), result(cost=0.02)]])
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "prompt", "text": "tidy TODO"})
        assert until(ws, "text")["text"] == "Sure."
        card = until(ws, "approval")
        assert card["target"] == "TODO.md" and registry.pending_count(pid) == 1
        ws.send_json({"type": "approve", "request_id": card["request_id"]})
        assert until(ws, "text")["text"] == "decision=allow"
        done = until(ws, "turn_done")
        assert done["cost_usd"] == 0.02 and registry.pending_count(pid) == 0


def test_reconnect_replays_turn_and_waiting_approval(sample_project, prefs_path):
    registry, client = desk(sample_project, prefs_path, [[init(), delta("Working"), ask_tool("Bash", command="make")]])
    pid = registry.selected.id
    url = f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}"
    with client:
        with client.websocket_connect(url) as ws:
            until(ws, "hello")
            ws.send_json({"type": "prompt", "text": "build"})
            until(ws, "approval")
        with client.websocket_connect(url) as ws:            # the page reloaded
            hello = ws.receive_json()
            assert hello["state"] == "running"
            seen = [ws.receive_json()["type"] for _ in range(4)]
            assert seen == ["turn_start", "session", "text", "approval"]


def test_agent_start_failure_message(sample_project, prefs_path):
    registry, client = desk(sample_project, prefs_path, [], fail=CLINotFoundError("no"))
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "prompt", "text": "hi"})
        err = until(ws, "error")
        assert err["retry"] is True and "not found on this PC" in err["message"] and "Traceback" not in err["message"]


def test_second_answer_reports_answered(sample_project, prefs_path):
    registry, client = desk(sample_project, prefs_path, [[init(), ask_tool("Bash", command="make"), result()]])
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "prompt", "text": "x"})
        card = until(ws, "approval")
        ws.send_json({"type": "deny", "request_id": card["request_id"]})
        until(ws, "turn_done")
        ws.send_json({"type": "approve", "request_id": card["request_id"]})
        assert until(ws, "answered")["request_id"] == card["request_id"]


class PhoneChannel:
    """A fake channel: replies are fed from the test; everything sent is recorded."""

    name = "phone"

    def __init__(self):
        self.inbox: asyncio.Queue = asyncio.Queue()
        self.sent = []

    async def send_approval(self, request):
        self.sent.append(("approval", request.request_id, request.target))
        await self.inbox.put(ChannelReply("approve", request.request_id))     # the owner taps Approve

    async def send_text(self, text):
        self.sent.append(("text", text))

    async def replies(self):
        while True:
            yield await self.inbox.get()


def test_ask_from_phone_approves_on_phone(sample_project, prefs_path):
    phone = PhoneChannel()
    registry, client = desk(sample_project, prefs_path, [[init(), ask_tool("Write", file_path="a.md", content="x"), result(cost=0.3)]],
                            channel=phone)
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        client.portal.call(phone.inbox.put, ChannelReply("ask", text="write a.md"))
        assert until(ws, "turn_start")["prompt"] == "write a.md"
        assert until(ws, "text")["text"] == "decision=allow"            # approved from the phone
        until(ws, "turn_done")
    kinds = [s[0] for s in phone.sent]
    assert kinds[:2] == ["text", "approval"] and phone.sent[1][2] == "a.md"
    assert phone.sent[-1] == ("text", "[Sample] Turn done (~$0.30 estimate)")


def test_ask_turn_cannot_edit_but_edit_turn_can(sample_project, prefs_path):
    """spec-003 L5: an Ask turn's Edit is denied without a card; the next Edit turn asks as usual."""
    registry, client = desk(sample_project, prefs_path, [
        [init(), ask_tool("Edit", file_path="TODO.md", new_string="x"), result()],
        [ask_tool("Edit", file_path="TODO.md", new_string="x"), result()]])
    pid = registry.selected.id
    target = {"file": "specs/001-alpha/spec.md", "heading": "Objective", "kind": "paragraph", "text": "Alpha."}
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "ask", "mode": "ask", "words": "what is this?", "target": target})
        assert until(ws, "text")["text"] == "decision=deny"
        until(ws, "turn_done")
        assert registry.pending_count(pid) == 0
        ws.send_json({"type": "ask", "mode": "edit", "words": "shorter", "target": target})
        card = until(ws, "approval")
        assert card["tool_name"] == "Edit"
        ws.send_json({"type": "approve", "request_id": card["request_id"]})
        assert until(ws, "text")["text"] == "decision=allow"
        until(ws, "turn_done")


def test_ask_message_starts_turn(sample_project, prefs_path):
    """spec-003 R6, R7: an `ask` from the page becomes one turn; the server names the .md source, not the page."""
    (sample_project / "specs" / "001-alpha" / "spec.html").write_text("<body>x</body>", encoding="utf-8")
    registry, client = desk(sample_project, prefs_path, [[init(), delta("ok"), result()]])
    pid = registry.selected.id
    target = {"file": "specs/001-alpha/spec.html", "source": "evil.md", "heading": "Objective", "kind": "paragraph", "text": "Alpha does a thing."}
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        ws.send_json({"type": "ask", "mode": "edit", "words": "say two things", "target": target})
        prompt = until(ws, "turn_start")["prompt"]
        assert 'specs/001-alpha/spec.html, section "Objective"' in prompt and "> Alpha does a thing." in prompt
        assert "Edit specs/001-alpha/spec.md" in prompt and "evil.md" not in prompt
        assert prompt.rstrip().endswith("say two things")
        until(ws, "turn_done")
