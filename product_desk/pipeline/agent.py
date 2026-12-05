"""One stage = one Claude Code call through the Agent SDK; read-only unless it is a build stage in a worktree."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

from claude_agent_sdk import (
    AssistantMessage, ClaudeAgentOptions, PermissionResultAllow, PermissionResultDeny, ResultMessage, TextBlock, query,
)

from product_desk.pipeline.config import BUILD_TOOLS, READ_TOOLS, Stage

logger = logging.getLogger(__name__)
WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


@dataclass
class AgentReply:
    text: str
    cost_usd: float = 0.0
    error: str = ""


class Agent(Protocol):
    async def run(self, stage: Stage, system: str, prompt: str, cwd: Path) -> AgentReply: ...


def guard(cwd: Path, bash_allow: List[str]):
    """Build stages: writes only inside the worktree, Bash only for the allowed command prefixes, never git push."""
    root = cwd.resolve()

    async def can_use(tool: str, data: Dict[str, Any], _ctx: Any):
        if tool in WRITE_TOOLS:
            target = Path(str(data.get("file_path") or data.get("notebook_path") or ""))
            target = (root / target) if not target.is_absolute() else target
            try:
                target.resolve().relative_to(root)
            except ValueError:
                return PermissionResultDeny(message=f"writes are limited to the worktree {root}")
            return PermissionResultAllow()
        if tool == "Bash":
            cmd = str(data.get("command", "")).strip()
            if "git push" in cmd or not any(cmd.startswith(p) for p in bash_allow if p):
                return PermissionResultDeny(message="only the run's test command may run here")
            return PermissionResultAllow()
        if tool in READ_TOOLS:
            return PermissionResultAllow()
        return PermissionResultDeny(message=f"{tool} is not available in this stage")
    return can_use


class ClaudeAgent:
    """The real agent: the owner's Claude Code login (API key variables are removed by the CLI entry point).
    `cli_path` picks the Claude Code CLI (None: the SDK's bundled copy)."""

    def __init__(self, cli_path: Optional[str] = None) -> None:
        self.cli_path = cli_path

    def options(self, stage: Stage, system: str, cwd: Path) -> ClaudeAgentOptions:
        build = stage.kind == "build"
        return ClaudeAgentOptions(
            cwd=str(cwd),
            system_prompt={"type": "preset", "preset": "claude_code", "append": system},
            allowed_tools=[] if build else list(READ_TOOLS),   # build: the guard decides every tool
            disallowed_tools=[] if build else ["Edit", "Write", "MultiEdit", "NotebookEdit", "Bash", "WebFetch", "WebSearch"],
            tools=BUILD_TOOLS if build else READ_TOOLS,
            can_use_tool=guard(cwd, stage.bash_allow) if build else None,
            permission_mode="default",                 # never bypassPermissions
            setting_sources=["project"],               # the project's CLAUDE.md, so stages know its rules
            model=stage.model,
            max_budget_usd=stage.max_usd,
            stderr=lambda line: logger.debug("agent: %s", line),
            cli_path=self.cli_path,
        )

    async def run(self, stage: Stage, system: str, prompt: str, cwd: Path) -> AgentReply:
        build = stage.kind == "build"
        options = self.options(stage, system, cwd)
        texts: List[str] = []
        cost = 0.0

        async def prompts():                           # can_use_tool needs streaming input
            yield {"type": "user", "message": {"role": "user", "content": prompt}}

        async def consume() -> None:
            nonlocal cost
            async for msg in query(prompt=prompts() if build else prompt, options=options):
                if isinstance(msg, AssistantMessage):
                    texts.extend(b.text for b in msg.content if isinstance(b, TextBlock))
                elif isinstance(msg, ResultMessage):
                    cost = msg.total_cost_usd or 0.0
                    if msg.is_error:
                        raise RuntimeError(msg.result or msg.subtype)
        try:
            await asyncio.wait_for(consume(), stage.timeout_s)
        except asyncio.TimeoutError:
            return AgentReply("\n".join(texts), cost, f"stopped after {stage.timeout_s:.0f} s")
        except Exception as exc:                       # the run shows the stage as failed, with this message
            text = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
            return AgentReply("\n".join(texts), cost, text[:300])
        return AgentReply("\n".join(texts), cost)
