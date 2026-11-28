"""A stand-in for ClaudeSDKClient: each query plays a script of SDK messages."""

import asyncio
from typing import Any, Callable, List, Optional

from claude_agent_sdk import (
    AssistantMessage, ResultMessage, StreamEvent, SystemMessage, TextBlock, ToolResultBlock, ToolUseBlock, UserMessage,
)

Step = Any            # an SDK message, or an async callable(client) run at that point


def init(source="none", session_id="s-1"):
    return SystemMessage(subtype="init", data={"session_id": session_id, "model": "claude-test", "apiKeySource": source})


def delta(text):
    return StreamEvent(uuid="u", session_id="s-1", event={"type": "content_block_delta", "delta": {"type": "text_delta", "text": text}})


def tool_use(tid, name, **inp):
    return AssistantMessage(content=[ToolUseBlock(id=tid, name=name, input=inp)], model="claude-test",
                            usage={"input_tokens": 1000, "cache_read_input_tokens": 9000})


def tool_result(tid, error=False):
    return UserMessage(content=[ToolResultBlock(tool_use_id=tid, content="ok", is_error=error)])


def result(cost=0.05, session_id="s-1", window=100_000):
    return ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                         session_id=session_id, total_cost_usd=cost, usage={"input_tokens": 99_999},
                         model_usage={"claude-test": {"contextWindow": window}})


class FakeClient:
    """Scripts are consumed one per query(); `instances` records every client made."""

    instances: List["FakeClient"] = []

    def __init__(self, options, scripts: List[List[Step]], fail_connect: Optional[BaseException] = None):
        self.options = options
        self.scripts = scripts
        self.fail_connect = fail_connect
        self.queue: asyncio.Queue = asyncio.Queue()
        self.prompts: List[str] = []
        self.interrupted = asyncio.Event()
        FakeClient.instances.append(self)

    @classmethod
    def factory(cls, scripts, fail_connect=None) -> Callable:
        return lambda options: cls(options, scripts, fail_connect)

    async def connect(self, prompt=None):
        if self.fail_connect is not None:
            raise self.fail_connect

    async def query(self, prompt):
        self.prompts.append(prompt)
        script = self.scripts.pop(0)
        asyncio.get_running_loop().create_task(self._play(script))

    async def _play(self, script):
        for step in script:
            if callable(step):
                await step(self)
            else:
                await self.queue.put(step)
            await asyncio.sleep(0)

    async def receive_messages(self):
        while True:
            item = await self.queue.get()
            if isinstance(item, BaseException):
                raise item
            yield item

    async def interrupt(self):
        self.interrupted.set()

    async def disconnect(self):
        pass


async def wait_interrupt(client):
    await asyncio.wait_for(client.interrupted.wait(), 5)


def ask_tool(name, **inp):
    """A step that calls can_use_tool like the CLI does, then reports the decision as text."""
    async def step(client):
        from claude_agent_sdk import ToolPermissionContext
        decision = await client.options.can_use_tool(name, inp, ToolPermissionContext(tool_use_id="t"))
        # Like the real SDK: streamed deltas first, then the whole message repeating them.
        await client.queue.put(delta(f"decision={decision.behavior}"))
        await client.queue.put(AssistantMessage(content=[TextBlock(text=f"decision={decision.behavior}")], model="m"))
    return step
