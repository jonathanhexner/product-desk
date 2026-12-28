"""One Claude Code session per project over the Agent SDK: options, streamed events, stop, failures (R7, R8, R10, R11)."""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    HookMatcher,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from product_desk.permissions import PermissionBroker, describe, refuse_bypass
from product_desk.watcher import FileWatcher

logger = logging.getLogger(__name__)

Emit = Callable[[Dict[str, Any]], Awaitable[None]]
ClientFactory = Callable[[ClaudeAgentOptions], Any]
OnSession = Callable[[str, str], None]                 # (session id, title): feeds the session index (R12)

# Either one would bill desk turns to an API key instead of the owner's subscription login (2026-11-28 decision).
CREDENTIAL_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
DEFAULT_WINDOW = 200_000
EDIT_TOOLS = "Edit|Write|MultiEdit|NotebookEdit"
DRAIN_WAIT_S = 15.0


class SessionBusy(RuntimeError):
    """A turn is already running."""


def scrub_credentials() -> List[str]:
    """Drop API-key variables from the desk's own environment (the owner's shell keeps them)."""
    removed = [v for v in CREDENTIAL_VARS if os.environ.pop(v, None) is not None]
    if removed:
        logger.info("removed %s from the agent's environment: desk turns use the subscription login", ", ".join(removed))
    return removed


def plain_failure(exc: BaseException) -> str:
    """A failure as the owner should read it: no stack trace."""
    name = type(exc).__name__
    text = str(exc).strip().splitlines()[0] if str(exc).strip() else name
    if name == "CLINotFoundError":
        return "Claude Code was not found on this PC. Install it, then press Retry."
    if "login" in text.lower() or "auth" in text.lower():
        return "Claude Code is not signed in. Run `claude` in a terminal and sign in, then press Retry."
    return f"The agent stopped: {text[:300]}"


class AgentSession:
    def __init__(self, project_root: Path, project_name: str, emit: Emit,
                 watcher: Optional[FileWatcher] = None, permission_mode: str = "default",
                 client_factory: ClientFactory = ClaudeSDKClient, timeout_s: float = 600.0,
                 cli_path: Optional[str] = None, append_prompt: str = "",
                 allow_commands: Tuple[str, ...] = ()) -> None:
        self.cli_path = cli_path                       # None: the SDK's bundled CLI
        self.append_prompt = append_prompt             # desk conventions for this project (spec-005)
        self.project_root = project_root
        self.emit = emit
        self.watcher = watcher
        self.permission_mode = refuse_bypass(permission_mode)
        self.client_factory = client_factory
        self.broker = PermissionBroker(project_name, self._announce, timeout_s, on_resolved=self._resolved, root=project_root)
        self.broker.trusted = tuple(allow_commands)
        self.session_id: Optional[str] = None
        self.state: Literal["idle", "running", "stopping"] = "idle"
        self.last_prompt = ""
        self.last_read_only = False
        self._client: Any = None
        self._reader: Optional[asyncio.Task] = None
        self._idle = asyncio.Event()
        self._idle.set()
        self._streamed = False
        self._last_usage: Dict[str, Any] = {}
        self._cost_so_far = 0.0                        # the SDK reports a running total per session
        self.title = ""                                # the session's first prompt, or the resumed session's title
        self.on_session: Optional[OnSession] = None

    # --- options --------------------------------------------------------
    def options(self, resume: Optional[str] = None) -> ClaudeAgentOptions:
        hooks: Dict[str, List[HookMatcher]] = {
            "PreToolUse": [HookMatcher(matcher="Bash", hooks=[self.broker.git_guard, self._bash_started]),
                           HookMatcher(matcher=EDIT_TOOLS, hooks=[self.broker.ask_turn_guard, self._own_edit])],
            "PostToolUse": [HookMatcher(matcher="Bash", hooks=[self._bash_finished])],
            "PostToolUseFailure": [HookMatcher(matcher="Bash", hooks=[self._bash_finished])],
        }
        return ClaudeAgentOptions(
            cwd=str(self.project_root),
            setting_sources=["user", "project", "local"],     # the same settings as the CLI (R7)
            permission_mode=self.permission_mode,              # never bypassPermissions
            can_use_tool=self.broker.ask,
            include_partial_messages=True,
            resume=resume,
            hooks=hooks,
            stderr=lambda line: logger.debug("agent: %s", line),
            cli_path=self.cli_path,
            # Claude Code's own system prompt, as in the CLI, plus the desk's conventions for this project.
            system_prompt={"type": "preset", "preset": "claude_code", "append": self.append_prompt},
        )

    # --- hooks feeding the file watcher (R6) -----------------------------
    async def _own_edit(self, input_data: Dict[str, Any], _tool_use_id: Optional[str], _ctx: Any) -> Dict[str, Any]:
        path = (input_data.get("tool_input") or {}).get("file_path") or (input_data.get("tool_input") or {}).get("notebook_path")
        if self.watcher is not None and path:
            self.watcher.mark_own((self.project_root / path) if not os.path.isabs(path) else Path(path))
        return {}

    async def _bash_started(self, _input: Dict[str, Any], _id: Optional[str], _ctx: Any) -> Dict[str, Any]:
        if self.watcher is not None:
            self.watcher.bash_started()
        return {}

    async def _bash_finished(self, _input: Dict[str, Any], _id: Optional[str], _ctx: Any) -> Dict[str, Any]:
        if self.watcher is not None:
            self.watcher.bash_finished()
        return {}

    async def _resolved(self, request, allowed: bool) -> None:
        """Every page drops the card, also when it was answered on the phone or timed out."""
        await self.emit({"type": "approval_done", "request_id": request.request_id, "allowed": allowed})

    async def _announce(self, request) -> None:
        await self.emit({"type": "approval", **request.to_dict()})

    # --- lifecycle --------------------------------------------------------
    def pending_count(self) -> int:
        return self.broker.pending_count()

    async def start(self) -> None:
        scrub_credentials()
        client = self.client_factory(self.options(resume=self.session_id))
        await client.connect()
        self._client = client
        self._reader = asyncio.get_running_loop().create_task(self._read())

    async def send(self, prompt: str, read_only: bool = False) -> None:
        """Start a turn; `read_only` (an Ask turn from the page) denies the file-writing tools for this turn."""
        if self.state == "stopping":
            try:
                await asyncio.wait_for(self._idle.wait(), DRAIN_WAIT_S)
            except asyncio.TimeoutError:
                pass
        if self.state != "idle":
            raise SessionBusy("a turn is running; press Stop first")
        self.last_prompt = prompt
        self.last_read_only = read_only
        if not self.title:
            self.title = prompt
        if self._client is None:
            try:
                await self.start()
            except Exception as exc:
                logger.warning("agent start failed: %s", exc)
                await self.emit({"type": "error", "message": plain_failure(exc), "retry": True})
                return
        self.state = "running"
        self.broker.read_only = read_only
        self._idle.clear()
        self._streamed = False
        await self.emit({"type": "turn_start", "prompt": prompt})
        await self._client.query(prompt)

    async def retry(self) -> None:
        if self.last_prompt:
            await self.send(self.last_prompt, self.last_read_only)

    async def interrupt(self) -> None:
        """Stop: deny what waits, interrupt the turn, drop its output until its result arrives (R10)."""
        if self.state != "running" or self._client is None:
            return
        self.state = "stopping"
        self.broker.deny_all()
        try:
            await self._client.interrupt()
        except Exception as exc:
            logger.warning("interrupt failed: %s", exc)
            await self._finish_turn({"type": "turn_done", "stopped": True})

    async def resume(self, session_id: Optional[str], title: str = "") -> None:
        """Continue `session_id` through the SDK's `resume` on the next prompt; None starts a new conversation (R12)."""
        if self.state != "idle":
            raise SessionBusy("a turn is running; press Stop first")
        await self.close()
        self.session_id = session_id
        self.title = title if session_id else ""
        self.last_prompt = ""
        self._cost_so_far = 0.0

    async def close(self) -> None:
        self.broker.deny_all()
        if self._reader is not None:
            self._reader.cancel()
        if self._client is not None:
            try:
                await self._client.disconnect()
            except Exception:
                pass
        self._client = None

    async def _finish_turn(self, event: Dict[str, Any]) -> None:
        self.state = "idle"
        self.broker.read_only = False
        self._idle.set()
        if self.watcher is not None:
            self.watcher.turn_finished()
        await self.emit(event)

    # --- events -------------------------------------------------------------
    async def _read(self) -> None:
        try:
            async for message in self._client.receive_messages():
                await self._handle(message)
            raise RuntimeError("the agent process ended")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("agent session ended: %s", exc)
            self._client = None
            was_busy = self.state != "idle"
            self.broker.deny_all()
            self.broker.read_only = False
            self.state = "idle"
            self._idle.set()
            if was_busy:
                await self.emit({"type": "error", "message": plain_failure(exc), "retry": True})

    async def _handle(self, message: Any) -> None:
        if isinstance(message, SystemMessage):
            if message.subtype == "init":
                self.session_id = message.data.get("session_id") or self.session_id
                self._record()
                source = message.data.get("apiKeySource")
                await self.emit({"type": "session", "session_id": self.session_id, "model": message.data.get("model"),
                                 "credential": source})
                if source not in (None, "none"):
                    await self.emit({"type": "warning", "message":
                                     f"This session signed in with {source}, not your subscription login; turns may be billed to it."})
            return
        if isinstance(message, ResultMessage):
            self.session_id = message.session_id or self.session_id
            await self._finish_turn(self._summary(message, stopped=self.state == "stopping"))
            return
        if self.state == "stopping":
            return                                     # drained: a stopped turn shows nothing more
        if isinstance(message, StreamEvent):
            event = message.event or {}
            delta = event.get("delta") or {}
            if message.parent_tool_use_id is None and event.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
                self._streamed = True
                await self.emit({"type": "text", "text": delta.get("text", "")})
            return
        if isinstance(message, AssistantMessage):
            if message.usage and message.parent_tool_use_id is None:
                self._last_usage = message.usage
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    target, summary = describe(block.name, block.input or {}, self.project_root)
                    await self.emit({"type": "tool", "id": block.id, "name": block.name, "target": target,
                                     "summary": summary, "state": "running", "sub": message.parent_tool_use_id is not None})
                elif isinstance(block, TextBlock) and not self._streamed and message.parent_tool_use_id is None:
                    await self.emit({"type": "text", "text": block.text})
            self._streamed = False
            return
        if isinstance(message, UserMessage) and isinstance(message.content, list):
            for block in message.content:
                if isinstance(block, ToolResultBlock):
                    await self.emit({"type": "tool", "id": block.tool_use_id, "state": "failed" if block.is_error else "done"})

    def _record(self) -> None:
        if self.on_session is None or not self.session_id:
            return
        try:
            self.on_session(self.session_id, self.title or self.last_prompt)
        except Exception as exc:                       # the chat goes on without its index entry
            logger.warning("session index not updated: %s", exc)

    def _summary(self, result: ResultMessage, stopped: bool) -> Dict[str, Any]:
        """Turn summary (R8): cost, and context fill as an estimate from the last call's input tokens."""
        usage = self._last_usage or result.usage or {}
        used = sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        windows = [int(m.get("contextWindow") or 0) for m in (result.model_usage or {}).values()]
        window = max(windows) if windows and max(windows) else DEFAULT_WINDOW
        total = result.total_cost_usd
        turn_cost = None
        if total is not None:
            if total < self._cost_so_far:                # a new agent process (Retry) starts its total again
                self._cost_so_far = 0.0
            turn_cost, self._cost_so_far = total - self._cost_so_far, total
        return {"type": "turn_done", "stopped": stopped, "is_error": bool(result.is_error) and not stopped,
                "error": "; ".join(result.errors or []) if result.is_error and not stopped else "",
                "cost_usd": turn_cost, "session_cost_usd": total, "context_pct": round(100 * used / window, 1) if used else None,
                "session_id": result.session_id, "estimate": True}
