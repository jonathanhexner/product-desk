"""The planner: the AI reads the request and the project and picks a template (and extra personas); the desk
builds and checks the run file from it, so the AI can't drop required stages (flaw F1)."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import time
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from product_desk.pipeline.agent import Agent
from product_desk.pipeline.config import PERSONAS, ConfigError, RunConfig, Stage, build_config
from product_desk.pipeline.skills import load_skill

JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)
PLAN_CONTRACT = """
## Output contract
End with exactly one ```json block:
{"template": "understand" | "change" | "full", "reason": "<at most 30 words>",
 "extra_personas": ["<optional, from: """ + ", ".join(PERSONAS) + """>"],
 "test_command": "<for full only: the project's test command, e.g. .venv/Scripts/python -m pytest -q; else empty>"}
"""


class PlanChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    template: Literal["understand", "change", "full"]
    reason: str = ""
    extra_personas: List[str] = Field(default_factory=list)
    test_command: str = ""


def check_command(command: str, project: Path) -> None:
    """The test command's program must exist (an absolute path, a path in the project, or on PATH)."""
    program = shlex.split(command, posix=False)[0].strip('"') if command.strip() else ""
    relative = not Path(program).is_absolute() and ("/" in program or "\\" in program)
    found = program and ((project / program).is_file() if relative else (Path(program).is_file() or shutil.which(program)))
    if not found:
        raise ConfigError(f"the test command can't run: '{program}' not found. Pass --test-command with a full path, "
                          "e.g. --test-command \"D:/my-project/.venv/Scripts/python -m pytest\"")


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:40].rstrip("-") or "run"


def new_folder(out: Path, request: str) -> Path:
    folder = out / f"{time.strftime('%Y%m%d-%H%M%S')}-{slug(request)}"
    folder.mkdir(parents=True, exist_ok=False)
    return folder


async def choose(request: str, project: Path, agent: Agent) -> PlanChoice:
    stage = Stage(id="planner", skill="desk-planner", title="Planner", max_usd=0.5, timeout_s=300)
    system = load_skill("desk-planner", project) + "\n" + PLAN_CONTRACT
    reply = await agent.run(stage, system, f"Project folder: {project}\nOwner's request: {request}", project)
    blocks = JSON_BLOCK.findall(reply.text or "")
    if reply.error or not blocks:
        return PlanChoice(template="understand" if "?" in request else "change",
                          reason=f"planner gave no plan ({reply.error or 'no json'}); default chosen")
    try:
        return PlanChoice(**json.loads(blocks[-1]))
    except (json.JSONDecodeError, ValidationError) as exc:
        return PlanChoice(template="change", reason=f"planner reply didn't parse ({str(exc)[:80]}); default chosen")


async def make_run(request: str, project: Path, out: Path, agent: Agent, template: Optional[str] = None,
                   test_command: str = "") -> Path:
    """Write <out>/<id>/run.yaml: the planner's choice (or the given template), checked by RunConfig."""
    if template:
        choice = PlanChoice(template=template, reason="chosen by the owner")
    else:
        choice = await choose(request, project, agent)
    if test_command:
        choice.test_command = test_command
    if choice.template == "full" and not choice.test_command:
        raise ConfigError('the full template needs a test command for build and verify: pass --test-command "..."')
    if choice.template == "full":
        check_command(choice.test_command, project)
    config: RunConfig = build_config(request, project, choice.template, choice.extra_personas, choice.reason,
                                     choice.test_command)
    folder = new_folder(out, request)
    config.save(folder / "run.yaml")
    return folder
