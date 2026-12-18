"""One stage = one Claude Code call through the Agent SDK.

No stage gets a shell: the desk runs the test command itself (testcmd.py). Every tool use goes through `guard`:
reads only inside the project (and the run's worktree), writes only inside the worktree and only for build stages."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Sequence

from claude_agent_sdk import (
    AssistantMessage, ClaudeAgentOptions, PermissionResultAllow, PermissionResultDeny, ResultMessage, TextBlock, query,
)

from product_desk.pipeline.config import READ_TOOLS, WRITE_TOOLS, Stage

logger = logging.getLogger(__name__)
PATH_KEYS = ("file_path", "notebook_path", "path")
# A build stage must not plant files that change how later tools or stages behave (settings hooks, git hooks, MCP).
PROTECTED = (".claude", ".git", ".mcp.json", ".desk")


@dataclass
class AgentReply:
    text: str
    cost_usd: float = 0.0
    error: str = ""


class Agent(Protocol):
    async def run(self, stage: Stage, system: str, prompt: str, cwd: Path) -> AgentReply: ...


def _inside(target: Path, roots: Sequence[Path]) -> bool:
    for root in roots:
        try:
            target.resolve().relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


def guard(cwd: Path, read_roots: Sequence[Path], can_write: bool):
    """The permission check for every tool call of a stage."""
    write_root = cwd.resolve()

    async def can_use(tool: str, data: Dict[str, Any], _ctx: Any):
        raw = next((str(data[k]) for k in PATH_KEYS if data.get(k)), "")
        target = Path(raw) if raw else cwd
        target = target if target.is_absolute() else cwd / target
        if tool in READ_TOOLS:
            pattern = str(data.get("pattern", "")) if tool == "Glob" else str(data.get("glob", ""))
            if pattern and (Path(pattern).is_absolute() or ".." in Path(pattern).parts or ":" in pattern):
                return PermissionResultDeny(message="search patterns must be relative to the project")
            if _inside(target, read_roots):
                return PermissionResultAllow()
            return PermissionResultDeny(message="this stage may only read inside the project")
        if tool in WRITE_TOOLS and can_write:
            if not _inside(target, [write_root]):
                return PermissionResultDeny(message=f"changes are limited to the worktree {write_root}")
            rel = target.resolve().relative_to(write_root).parts
            if rel and (rel[0] in PROTECTED or rel[-1] == "conftest.py" and len(rel) == 1):
                return PermissionResultDeny(message=f"{'/'.join(rel)} is protected: it would change how tools or tests run")
            return PermissionResultAllow()
        return PermissionResultDeny(message=f"{tool} is not available in this stage; the desk runs the tests itself")
    return can_use


def project_rules(project: Optional[Path]) -> str:
    """The project's CLAUDE.md, read from the owner's checkout (never the worktree), passed as text."""
    path = (project / "CLAUDE.md") if project else None
    if path is None or not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")[:20000]
    return "\n\n## The project's own rules (its CLAUDE.md)\n" + text


class ClaudeAgent:
    """The real agent: the owner's Claude Code login (API key variables are removed by the CLI entry point).
    `cli_path` picks the Claude Code CLI (None: the SDK's bundled copy)."""

    def __init__(self, cli_path: Optional[str] = None, project: Optional[Path] = None) -> None:
        self.cli_path = cli_path
        self.project = project

    def options(self, stage: Stage, system: str, cwd: Path) -> ClaudeAgentOptions:
        build = stage.kind == "build"
        roots = [cwd] + ([self.project] if self.project else [])
        rules = project_rules(self.project)
        return ClaudeAgentOptions(
            cwd=str(cwd),
            system_prompt={"type": "preset", "preset": "claude_code", "append": system + rules},
            tools=READ_TOOLS + (WRITE_TOOLS if build else []),
            allowed_tools=[],                          # every call goes through the guard
            can_use_tool=guard(cwd, roots, build),
            permission_mode="default",                 # never bypassPermissions
            setting_sources=[],                        # no settings files: a planted .claude/settings.json can't add hooks
            model=stage.model,
            max_budget_usd=stage.max_usd,
            stderr=lambda line: logger.debug("agent: %s", line),
            cli_path=self.cli_path,
        )

    async def run(self, stage: Stage, system: str, prompt: str, cwd: Path) -> AgentReply:
        options = self.options(stage, system, cwd)
        texts: List[str] = []
        cost = 0.0

        async def prompts():                           # can_use_tool needs streaming input
            yield {"type": "user", "message": {"role": "user", "content": prompt}}

        async def consume() -> None:
            nonlocal cost
            async for msg in query(prompt=prompts(), options=options):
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
