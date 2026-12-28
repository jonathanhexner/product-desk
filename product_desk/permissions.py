"""Approvals: park each tool call, question or plan until the page or a channel answers (R9, R13)."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple
from uuid import uuid4

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

from product_desk.channels.base import ApprovalRequest

logger = logging.getLogger(__name__)

TIMEOUT_S = 600.0
GIT_CHANGES = re.compile(r"\bgit\b(?:\s+-\S+(?:\s+\S+)?)*\s+(commit|push|merge|rebase|reset|tag|branch\s+-[dDmM])\b")
TARGET_KEYS = ("file_path", "notebook_path", "path", "command", "url", "pattern")
WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
ASK_TURN_DENIAL = "{tool} is not allowed in an Ask turn: it only answers. Use Edit on the page to change files."

Announce = Callable[[ApprovalRequest], Awaitable[None]]
Resolved = Callable[[ApprovalRequest, bool], Awaitable[None]]


class DeskPermissionError(ValueError):
    """A refused permission setting, worded for the owner."""


def refuse_bypass(mode: str) -> str:
    """The desk never runs with bypassPermissions, whatever config or prefs say (R9, D4)."""
    if mode == "bypassPermissions":
        raise DeskPermissionError("bypassPermissions is refused by the desk")
    return mode


def describe(tool_name: str, data: Dict[str, Any], root: Optional[Path] = None) -> Tuple[str, str]:
    """(target, summary) for a card: a path or command, never file contents; paths inside `root` made relative."""
    target = next((str(data[k]) for k in TARGET_KEYS if data.get(k)), "")
    if root is not None and target and not data.get("command"):
        try:
            target = Path(target).resolve().relative_to(root.resolve()).as_posix()
        except (ValueError, OSError):
            pass
    if tool_name == "Write":
        summary = f"{len(str(data.get('content', '')).splitlines())} lines"
    elif tool_name in ("Edit", "MultiEdit"):
        edits = data.get("edits") or [data]
        summary = f"{len(edits)} change(s), {sum(len(str(e.get('new_string', '')).splitlines()) for e in edits)} new lines"
    else:
        summary = str(data.get("description", ""))
    return target, summary


SHELL_TOOLS = ("Bash", "PowerShell")


def _split_plain(command: str) -> Optional[List[str]]:
    """Split `a && b` outside quotes. None when the command chains, pipes, redirects or substitutes anywhere
    outside single quotes (`$` and backticks run inside double quotes too). Quoted text may span lines."""
    parts: List[str] = []
    buf: List[str] = []
    quote = ""
    i = 0
    while i < len(command):
        ch = command[i]
        if quote:
            if ch == quote:
                quote = ""
            elif quote == '"' and (ch in "`$" or command.startswith('\\"', i)):
                return None                             # runs code, or hides where the quote really ends
            buf.append(ch)
        elif ch == "\\":
            return None                                 # outside quotes a backslash could hide a quote or a ;
        elif ch in "'\"":
            quote = ch
            buf.append(ch)
        elif command.startswith("&&", i):
            parts.append("".join(buf).strip())
            buf = []
            i += 2
            continue
        elif ch in ";|<>&`$\r\n":
            return None
        else:
            buf.append(ch)
        i += 1
    if quote:
        return None
    parts.append("".join(buf).strip())
    return parts


def trusted_command(command: str, trusted: Tuple[str, ...], root: Optional[Path]) -> bool:
    """spec-010: a project's desk.yaml `allow_commands` lets plain commands run without a card. Every part of an
    `a && b` chain must start with a trusted prefix (or be `cd` into the project); pipes, `;`, redirects and
    command substitution always ask."""
    parts = _split_plain(command) if trusted and command.strip() else None
    if not parts:
        return False
    for part in parts:
        if part.startswith("cd "):
            where = part[3:].strip().strip('"').strip("'")
            try:
                if root is not None and Path(where).resolve() == root.resolve():
                    continue
            except OSError:
                pass
            return False
        if not any(part == t or part.startswith(t + " ") for t in trusted):
            return False
    return True


class PermissionBroker:
    def __init__(self, project: str, announce: Announce, timeout_s: float = TIMEOUT_S,
                 on_resolved: Optional[Resolved] = None, root: Optional[Path] = None) -> None:
        self.project = project
        self.root = root
        self.announce = announce
        self.on_resolved = on_resolved
        self.timeout_s = timeout_s
        self._waiting: Dict[str, Tuple[asyncio.Future, ApprovalRequest]] = {}
        # Set for an Ask turn from the page (spec-003 L5): file-writing tools are denied without asking.
        self.read_only = False
        self.trusted: Tuple[str, ...] = ()            # desk.yaml allow_commands (spec-010)

    def pending(self) -> List[ApprovalRequest]:
        return [req for _f, req in self._waiting.values()]

    def pending_count(self) -> int:
        return len(self._waiting)

    async def ask(self, tool_name: str, input_data: Dict[str, Any], context: ToolPermissionContext):
        """The SDK's `can_use_tool`: wait for an answer; none in `timeout_s` means deny."""
        if self.read_only and tool_name in WRITE_TOOLS:
            logger.info("%s denied: Ask turn", tool_name)
            return PermissionResultDeny(message=ASK_TURN_DENIAL.format(tool=tool_name))
        if tool_name in SHELL_TOOLS and trusted_command(str(input_data.get("command", "")), self.trusted, self.root):
            logger.info("%s allowed by desk.yaml allow_commands", tool_name)
            return PermissionResultAllow(updated_input=input_data)
        request_id = uuid4().hex
        target, summary = describe(tool_name, input_data, self.root)
        kind = {"AskUserQuestion": "question", "ExitPlanMode": "plan"}.get(tool_name, "tool")
        request = ApprovalRequest(
            request_id=request_id, project=self.project, kind=kind, tool_name=tool_name,
            target=target, summary=summary, reason=context.decision_reason or "",
            questions=list(input_data.get("questions") or []) if kind == "question" else [],
            plan=str(input_data.get("plan", "")) if kind == "plan" else "",
        )
        future: asyncio.Future = asyncio.get_running_loop().create_future()
        self._waiting[request_id] = (future, request)
        try:
            await self.announce(request)
            allowed, answers = await asyncio.wait_for(future, timeout=self.timeout_s)
        except asyncio.TimeoutError:
            logger.info("approval %s timed out: denied", request_id)
            allowed, answers = False, None
        finally:
            self._waiting.pop(request_id, None)
        if self.on_resolved is not None:
            await self.on_resolved(request, allowed)
        if not allowed:
            return PermissionResultDeny(message="Denied by the owner (or no answer in 10 min)")
        if kind == "question":
            return PermissionResultAllow(updated_input={**input_data, "answers": answers or {}})
        return PermissionResultAllow(updated_input=input_data)

    def answer(self, request_id: str, allow: bool, text: str = "",
               answers: Optional[Dict[str, str]] = None) -> bool:
        """First answer wins; True when this one counted. `text` "option:<n>" picks a question option."""
        entry = self._waiting.get(request_id)
        if entry is None or entry[0].done():
            return False
        future, request = entry
        if request.kind == "question" and allow and answers is None:
            answers = self._option_answer(request, text)
            if answers is None:
                return False
        future.set_result((allow, answers))
        return True

    @staticmethod
    def _option_answer(request: ApprovalRequest, text: str) -> Optional[Dict[str, str]]:
        if not text.startswith("option:") or not request.questions:
            return None
        try:
            option = request.questions[0]["options"][int(text.split(":", 1)[1])]
        except (KeyError, IndexError, ValueError):
            return None
        return {str(request.questions[0].get("question", "")): str(option.get("label", ""))}

    def deny_all(self) -> int:
        """Stop: every waiting request is denied."""
        count = 0
        for future, _req in list(self._waiting.values()):
            if not future.done():
                future.set_result((False, None))
                count += 1
        return count

    async def git_guard(self, input_data: Dict[str, Any], tool_use_id: Optional[str], context: Any) -> Dict[str, Any]:
        """PreToolUse hook on Bash: git commands that change history or remotes always ask (R13)."""
        command = str((input_data.get("tool_input") or {}).get("command", ""))
        match = GIT_CHANGES.search(command)
        if match:
            return {"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "ask",
                "permissionDecisionReason": f"git {match.group(1).split()[0]} changes history or a remote; the desk always asks"}}
        return {}


    async def ask_turn_guard(self, input_data: Dict[str, Any], tool_use_id: Optional[str], context: Any) -> Dict[str, Any]:
        """PreToolUse hook on the write tools: an Ask turn can't change files, even when the project's rules or
        `acceptEdits` would let the write skip `can_use_tool` (spec-003 L5)."""
        tool_name = str(input_data.get("tool_name", ""))
        if not self.read_only or tool_name not in WRITE_TOOLS:
            return {}
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": ASK_TURN_DENIAL.format(tool=tool_name)}}


READ_ONLY_TOOLS = ("Read", "Grep", "Glob")


class ReadOnlyGuard:
    """Persona turns (spec-002 R3, decision 2026-11-28): only Read, Grep and Glob run; everything else is denied,
    without asking the owner. Used both as the SDK's `can_use_tool` and as a PreToolUse hook on every tool, so a
    settings allow-rule (which skips `can_use_tool`) can't let a write or a command through."""

    def __init__(self, allowed: Tuple[str, ...] = READ_ONLY_TOOLS) -> None:
        self.allowed = set(allowed)
        self.denied: List[str] = []                    # tool names refused this turn, for the answer card

    def allows(self, tool_name: str) -> bool:
        return tool_name in self.allowed

    async def can_use_tool(self, tool_name: str, input_data: Dict[str, Any], context: ToolPermissionContext):
        if self.allows(tool_name):
            return PermissionResultAllow(updated_input=input_data)
        self.denied.append(tool_name)
        return PermissionResultDeny(message=f"{tool_name} is not allowed: personas only read (Read, Grep, Glob)")

    async def pre_tool_use(self, input_data: Dict[str, Any], tool_use_id: Optional[str], context: Any) -> Dict[str, Any]:
        tool_name = str(input_data.get("tool_name", ""))
        if self.allows(tool_name):
            return {}
        self.denied.append(tool_name)
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": f"{tool_name} is not allowed: personas only read (Read, Grep, Glob)"}}
