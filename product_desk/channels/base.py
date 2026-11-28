"""The interface every message channel implements, so another channel later is one new file (R9)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Awaitable, Callable, Dict, List, Literal, Optional, Protocol

logger = logging.getLogger(__name__)

ApprovalKind = Literal["tool", "question", "plan"]


@dataclass(frozen=True)
class ApprovalRequest:
    request_id: str
    project: str                       # display name
    kind: ApprovalKind
    tool_name: str
    target: str                        # file path or command, never file contents
    summary: str                       # e.g. "24 lines"
    reason: str = ""                   # why it asks, e.g. the git guard's reason
    questions: List[Dict[str, Any]] = field(default_factory=list)   # AskUserQuestion
    plan: str = ""                     # ExitPlanMode

    def to_dict(self) -> Dict[str, Any]:
        return {"request_id": self.request_id, "project": self.project, "kind": self.kind,
                "tool_name": self.tool_name, "target": self.target, "summary": self.summary,
                "reason": self.reason, "questions": self.questions, "plan": self.plan}


@dataclass(frozen=True)
class ChannelReply:
    kind: Literal["approve", "deny", "ask", "status", "stop"]
    request_id: Optional[str] = None
    text: str = ""


class MessageChannel(Protocol):
    name: str

    async def send_approval(self, request: ApprovalRequest) -> None: ...

    async def send_text(self, text: str) -> None: ...

    def replies(self) -> AsyncIterator[ChannelReply]: ...      # only the owner's chat; others dropped


# Approve or deny by request id (text: a chosen option, "option:<n>"); True when this answer was the first.
AnswerFn = Callable[[str, bool, str], bool]
RemoteFn = Callable[[ChannelReply], Awaitable[str]]


async def pump(channel: MessageChannel, answer: AnswerFn, remote: RemoteFn) -> None:
    """Feed a channel's replies to the approvals (first answer wins) and to /ask, /status, /stop."""
    async for reply in channel.replies():
        try:
            if reply.kind in ("approve", "deny") and reply.request_id:
                first = answer(reply.request_id, reply.kind == "approve", reply.text)
                if not first:
                    await channel.send_text("Already answered.")
            else:
                text = await remote(reply)
                if text:
                    await channel.send_text(text)
        except Exception:                      # one bad reply must not stop the channel
            logger.exception("channel %s: reply failed", channel.name)
