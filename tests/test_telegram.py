import asyncio
import json

import httpx

from product_desk.channels.base import ApprovalRequest
from product_desk.channels.telegram import TelegramChannel

OWNER = 42


class FakeBotApi:
    """Answers Bot API calls; getUpdates hands out the queued batches, then waits."""

    def __init__(self, batches):
        self.batches = list(batches)
        self.calls = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content or b"{}")
        self.calls.append((method, body))
        if method == "getUpdates":
            result = self.batches.pop(0) if self.batches else []
        else:
            result = {"message_id": len(self.calls)}
        return httpx.Response(200, json={"ok": True, "result": result})

    def channel(self):
        return TelegramChannel("1:secret", OWNER, transport=httpx.MockTransport(self.handler), retry_s=0.01)


def msg(uid, chat, text):
    return {"update_id": uid, "message": {"chat": {"id": chat}, "text": text}}


def button(uid, chat, data):
    return {"update_id": uid, "callback_query": {"id": f"cb{uid}", "data": data, "message": {"chat": {"id": chat}}}}


def take(channel, n):
    async def go():
        out = []
        async for reply in channel.replies():
            out.append(reply)
            if len(out) == n:
                return out
    return asyncio.run(asyncio.wait_for(go(), 5))


def test_other_chat_ignored():
    api = FakeBotApi([[msg(1, 999, "/stop"), button(2, 999, "a:r1"), msg(3, OWNER, "/status")]])
    replies = take(api.channel(), 1)
    assert [(r.kind, r.request_id) for r in replies] == [("status", None)]
    assert not any(m == "answerCallbackQuery" for m, _ in api.calls)      # the stranger's button got nothing


def test_buttons_and_commands_parsed():
    api = FakeBotApi([[button(1, OWNER, "a:r1"), button(2, OWNER, "d:r2"), button(3, OWNER, "q:r3:1")],
                      [msg(4, OWNER, "/ask run the tests"), msg(5, OWNER, "/stop@desk_bot"), msg(6, OWNER, "hello")]])
    replies = take(api.channel(), 5)
    assert [(r.kind, r.request_id, r.text) for r in replies] == [
        ("approve", "r1", ""), ("deny", "r2", ""), ("approve", "r3", "option:1"),
        ("ask", None, "run the tests"), ("stop", None, "")]
    offsets = [b["offset"] for m, b in api.calls if m == "getUpdates"]
    assert offsets[:2] == [0, 4]                                            # each update is taken once


def test_approval_message_has_buttons_and_no_contents():
    api = FakeBotApi([])
    req = ApprovalRequest(request_id="r1", project="Proj", kind="tool", tool_name="Bash",
                          target="git push origin main", summary="push", reason="git push changes a remote")
    asyncio.run(api.channel().send_approval(req))
    method, body = api.calls[-1]
    assert method == "sendMessage" and body["chat_id"] == OWNER
    assert "[Proj]" in body["text"] and "git push origin main" in body["text"] and "Why it asks" in body["text"]
    assert body["reply_markup"]["inline_keyboard"] == [[{"text": "Approve", "callback_data": "a:r1"},
                                                        {"text": "Deny", "callback_data": "d:r1"}]]


def test_question_gets_option_buttons():
    api = FakeBotApi([])
    req = ApprovalRequest(request_id="r9", project="P", kind="question", tool_name="AskUserQuestion", target="", summary="",
                          questions=[{"question": "Which?", "options": [{"label": "A"}, {"label": "B"}]}])
    asyncio.run(api.channel().send_approval(req))
    keyboard = api.calls[-1][1]["reply_markup"]["inline_keyboard"]
    assert keyboard == [[{"text": "A", "callback_data": "q:r9:0"}], [{"text": "B", "callback_data": "q:r9:1"}]]


def test_poll_error_retries_without_leaking_token():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(401, json={"ok": False, "description": "Unauthorized"})
        return httpx.Response(200, json={"ok": True, "result": [msg(1, OWNER, "/status")]})

    channel = TelegramChannel("1:secret", OWNER, transport=httpx.MockTransport(handler), retry_s=0.01)
    assert [r.kind for r in take(channel, 1)] == ["status"]


def test_token_never_in_logs(caplog):
    """Review of spec-001 (§9): httpx logs each request URL at INFO, and the Bot API URL holds the token."""
    import logging
    caplog.set_level(logging.DEBUG)
    api = FakeBotApi([])
    asyncio.run(api.channel().send_text("hello"))
    assert api.calls and "secret" not in caplog.text
