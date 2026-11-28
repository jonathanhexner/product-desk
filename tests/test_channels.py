import asyncio

import pytest

from product_desk.channels import ChannelError, make_channel
from product_desk.channels.base import ChannelReply, pump
from product_desk.channels.telegram import TelegramChannel
from product_desk.prefs import Prefs


class FakeChannel:
    name = "fake"

    def __init__(self, replies):
        self._replies = replies
        self.sent = []

    async def send_approval(self, request):
        self.sent.append(("approval", request.request_id))

    async def send_text(self, text):
        self.sent.append(("text", text))

    async def replies(self):
        for reply in self._replies:
            yield reply


def test_first_answer_wins():
    answered = set()
    calls = []

    def answer(request_id, allow, text):
        calls.append((request_id, allow))
        if request_id in answered:
            return False
        answered.add(request_id)
        return True

    async def remote(reply):
        return ""

    channel = FakeChannel([ChannelReply("approve", "r1"), ChannelReply("deny", "r1")])
    asyncio.run(pump(channel, answer, remote))
    assert calls == [("r1", True), ("r1", False)]
    assert channel.sent == [("text", "Already answered.")]


def test_commands_go_to_remote_and_reply():
    seen = []

    async def remote(reply):
        seen.append(reply)
        return f"got {reply.kind}"

    channel = FakeChannel([ChannelReply("ask", text="run tests"), ChannelReply("status")])
    asyncio.run(pump(channel, lambda *a: True, remote))
    assert [r.kind for r in seen] == ["ask", "status"] and seen[0].text == "run tests"
    assert channel.sent == [("text", "got ask"), ("text", "got status")]


def test_bad_reply_does_not_stop_pump():
    async def remote(reply):
        if reply.kind == "status":
            raise RuntimeError("boom")
        return "ok"

    channel = FakeChannel([ChannelReply("status"), ChannelReply("ask", text="x")])
    asyncio.run(pump(channel, lambda *a: True, remote))
    assert channel.sent == [("text", "ok")]


def test_make_channel(tmp_path):
    assert make_channel(Prefs(path=tmp_path / "p.json")) is None
    channel = make_channel(Prefs(path=tmp_path / "p.json", channel={"kind": "telegram", "token": "1:abc", "chat_id": 42}))
    assert isinstance(channel, TelegramChannel) and channel.chat_id == 42
    with pytest.raises(ChannelError, match="needs 'token' and 'chat_id'"):
        make_channel(Prefs(path=tmp_path / "p.json", channel={"kind": "telegram"}))
    with pytest.raises(ChannelError, match="unknown channel 'pigeon'"):
        make_channel(Prefs(path=tmp_path / "p.json", channel={"kind": "pigeon"}))
