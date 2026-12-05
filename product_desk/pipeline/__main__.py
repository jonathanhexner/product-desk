"""`python -m product_desk.pipeline`: plan a run, run it, answer a gate, see its status (ASCII output)."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from product_desk.agent_session import scrub_credentials
from product_desk.claude_cli import resolve as resolve_cli
from product_desk.prefs import Prefs, PrefsError
from product_desk.pipeline import page
from product_desk.pipeline.agent import ClaudeAgent
from product_desk.pipeline.config import ConfigError
from product_desk.pipeline.plan import make_run
from product_desk.pipeline.runner import Run, Runner
from product_desk.pipeline.skills import SkillError

logger = logging.getLogger("product_desk.pipeline")


def default_out(project: Path) -> Path:
    return project / ".desk" / "runs"


def summary(run: Run) -> str:
    lines = [f"run: {run.folder}", f"template: {run.config.template}  status: {run.state['status']}  "
             f"cost: ~${run.state.get('cost_usd', 0):.2f} (estimate)"]
    for s in run.config.stages:
        st = run.state["stages"][s.id]
        extra = st.get("verdict") or st.get("reason") or st.get("error") or ""
        lines.append(f"  {s.id:<17} {st['status']:<8} {extra}"[:110])
    stopped = [s.id for s in run.config.stages if run.state["stages"][s.id].get("verdict") in ("park", "drop", "block")
               and s.stops_run and s.id not in run.state.get("overridden", [])]
    if stopped:
        lines.append(f"stopped by: {', '.join(stopped)} -> to go ahead anyway: run <folder> --override {stopped[0]}")
    if run.state["status"] == "waiting":
        lines.append(f"waiting on: {', '.join(run.state.get('waiting_on', []))} -> "
                     f"run again with --approve <stage> [--answer \"...\"]")
    lines.append(f"page: {run.folder / 'index.html'}")
    return "\n".join(lines).encode("ascii", "replace").decode("ascii")


def progress():
    """One line per stage change, so a long run shows it is alive."""
    seen = {}

    def on_change(run: Run) -> None:
        page.write(run)
        for sid, st in run.state["stages"].items():
            key = (st["status"], st.get("verdict"))
            if seen.get(sid) != key and st["status"] != "pending":
                seen[sid] = key
                extra = st.get("verdict") or st.get("reason") or st.get("error") or ""
                print(f"  {sid:<17} {st['status']:<8} {extra}"[:110].encode("ascii", "replace").decode("ascii"), flush=True)
    return on_change


AGENT = {"cli": None}                                  # set once in main(): which Claude Code CLI runs the stages


def agent() -> ClaudeAgent:
    return ClaudeAgent(AGENT["cli"])


async def execute(folder: Path, approve: str = "", answer: str = "", override: str = "") -> Run:
    run = Run(folder)
    if override:
        run.override(override)
    if approve:
        run.approve(approve, answer)
    elif answer:                                       # answers to a stage that stopped the run: ask it again
        run.add_answers(answer)
        for s in run.config.stages:
            if run.state["stages"][s.id].get("verdict") in ("park", "drop", "block") and s.stops_run:
                run.reopen(s.id)
    page.write(run)
    await Runner(run, agent(), on_change=progress()).execute()
    return run


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="product_desk.pipeline", description="Persona pipeline runs for a project.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "go"):
        p = sub.add_parser(name, help="go: plan and run" if name == "go" else "plan only: write run.yaml to review or edit, then `run` it")
        p.add_argument("request")
        p.add_argument("--project", required=True)
        p.add_argument("--template", choices=["understand", "change", "full"], help="skip the planner")
        p.add_argument("--out", help="runs folder (default <project>/.desk/runs)")
        p.add_argument("--test-command", default="", help="full template: the command build and verify may run")
    r = sub.add_parser("run", help="run (or continue) a planned run")
    r.add_argument("folder")
    r.add_argument("--approve", default="", help="a gate stage to approve")
    r.add_argument("--answer", default="", help="your answers: with --approve for a gate; alone, re-asks the stage that stopped the run")
    r.add_argument("--override", default="", help="overrule a stage's park / drop / block verdict and continue")
    for sp in sub.choices.values():
        sp.add_argument("--cli", default="", help="Claude Code CLI: installed, bundled or a path to claude.exe "
                                                   "(default: prefs.json 'cli', which defaults to installed)")
    s = sub.add_parser("status", help="show a run's status")
    s.add_argument("folder")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    if args.cmd != "status":
        scrub_credentials()                            # turns use the subscription login
        try:
            setting = getattr(args, "cli", "") or Prefs.load().cli
            AGENT["cli"], described = resolve_cli(setting)
        except (ValueError, PrefsError) as exc:
            print(f"error: {exc}".encode("ascii", "replace").decode("ascii"))
            return 2
        print(f"Claude Code CLI: {described}".encode("ascii", "replace").decode("ascii"))
    try:
        if args.cmd in ("plan", "go"):
            project = Path(args.project).resolve()
            if not project.is_dir():
                print(f"error: no folder {project}")
                return 2
            out = Path(args.out).resolve() if args.out else default_out(project)
            folder = asyncio.run(make_run(args.request, project, out, agent(), args.template, args.test_command))
            run = Run(folder)
            page.write(run)
            if args.cmd == "go":
                run = asyncio.run(execute(folder))
            print(summary(run))
            return 0
        folder = Path(args.folder).resolve()
        if args.cmd == "status":
            print(summary(Run(folder)))
            return 0
        run = asyncio.run(execute(folder, args.approve, args.answer, args.override))
        print(summary(run))
        return 0 if run.state["status"] in ("done", "waiting") else 1
    except (ConfigError, SkillError) as exc:
        print(f"error: {exc}".encode("ascii", "replace").decode("ascii"))
        return 2


if __name__ == "__main__":
    sys.exit(main())
