"""`python -m product_desk.pipeline`: plan, check, run and read runs; the owner's decisions are separate commands.

For the AI (safe to allow in Claude Code's permissions): plan, go, run, check, status, list, clean.
For the owner only (keep them out of any allow-list, so Claude Code asks you): approve, answer, override, approve-plan."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import List

from product_desk.agent_session import scrub_credentials
from product_desk.claude_cli import resolve as resolve_cli
from product_desk.prefs import Prefs, PrefsError
from product_desk.pipeline import owner, page
from product_desk.pipeline.agent import ClaudeAgent
from product_desk.pipeline.config import ConfigError, safety, safety_diff
from product_desk.pipeline.plan import make_run
from product_desk.pipeline.runner import Run, RunBusy, Runner, check, remove_worktree, worktree_path
from product_desk.pipeline.skills import SkillError

logger = logging.getLogger("product_desk.pipeline")
AI_COMMANDS = ("plan", "go", "run", "check", "status", "list", "clean")
OWNER_COMMANDS = ("approve", "answer", "override", "approve-plan")
MODEL_COMMANDS = ("plan", "go", "run")
AGENT = {"cli": None}                                  # set once in main(): which Claude Code CLI runs the stages


def ascii_out(text: str) -> None:
    print(text.encode("ascii", "replace").decode("ascii"), flush=True)


def default_out(project: Path) -> Path:
    return project / ".desk" / "runs"


def agent(project: Path) -> ClaudeAgent:
    return ClaudeAgent(AGENT["cli"], project)


def summary(run: Run) -> str:
    st = run.state
    lines = [f"run: {run.folder}", f"template: {run.config.template}  status: {st['status']}  "
             f"cost: ~${st.get('cost_usd', 0):.2f} (estimate)"]
    for s in run.config.stages:
        x = st["stages"][s.id]
        extra = x.get("tests") or x.get("verdict") or x.get("reason") or x.get("error") or ""
        if x.get("tests") and x.get("verdict"):
            extra = f"{x['verdict']}; tests {x['tests']}"
        lines.append(f"  {s.id:<17} {x['status']:<8} {extra}"[:140])
    folder = f'"{run.folder}"'
    if st["status"] == "needs-approval":
        lines.append("safety settings changed since you approved them:")
        lines += [f"  - {d}" for d in st.get("pending_safety", [])]
        lines.append(f"owner: to allow it, run: approve-plan {folder}")
    stopped = run.stopped_by()
    if stopped:
        lines.append(f"stopped by: {', '.join(stopped)}. Owner: answer its questions with  answer {folder} \"...\"  "
                     f"or go ahead anyway with  override {folder} {stopped[0]}")
    if st["status"] == "waiting":
        lines.append(f"waiting on: {', '.join(st.get('waiting_on', []))}. Owner: approve {folder} "
                     f"{(st.get('waiting_on') or ['<stage>'])[0]} [--answer \"...\"], then run it again")
    if worktree_path(run.folder).exists():
        lines.append(f"worktree (built code): {worktree_path(run.folder)}  - remove with: clean {folder}")
    lines.append(f"page: {run.folder / 'index.html'}")
    return "\n".join(lines)


def progress():
    """One line per stage change, so a long run shows it is alive."""
    seen = {}

    def on_change(run: Run) -> None:
        page.write(run)
        for sid, st in run.state["stages"].items():
            key = (st["status"], st.get("verdict"), st.get("tests"))
            if seen.get(sid) != key and st["status"] != "pending":
                seen[sid] = key
                extra = st.get("tests") or st.get("verdict") or st.get("reason") or st.get("error") or ""
                ascii_out(f"  {sid:<17} {st['status']:<8} {extra}"[:140])
    return on_change


async def execute(folder: Path) -> Run:
    run = Run(folder)
    page.write(run)
    await Runner(run, agent(Path(run.config.project)), on_change=progress()).execute()
    return run


def list_runs(project: Path) -> List[str]:
    lines = []
    for f in sorted(default_out(project).glob("*/run.yaml"), reverse=True)[:20]:
        try:
            run = Run(f.parent)
            lines.append(f"{run.state['status']:<15} ~${run.state.get('cost_usd', 0):>5.2f}  {f.parent.name}")
        except (ConfigError, ValueError) as exc:
            lines.append(f"{'unreadable':<15} {'':>7}  {f.parent.name}: {str(exc)[:80]}")
    return lines or [f"no runs in {default_out(project)}"]


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="product_desk.pipeline", description="Persona pipeline runs for a project.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "go"):
        p = sub.add_parser(name, help="go: plan and run" if name == "go" else "plan only: write run.yaml to read or edit, then `run` it")
        p.add_argument("request")
        p.add_argument("--project", required=True)
        p.add_argument("--template", choices=["understand", "change", "full"], help="skip the planner")
        p.add_argument("--out", help="runs folder (default <project>/.desk/runs)")
        p.add_argument("--test-command", default="", help="full template: the test command the desk runs (no shell)")
    sub.add_parser("run", help="run (or continue) a run").add_argument("folder")
    sub.add_parser("check", help="check run.yaml without running: errors, and safety changes waiting for the owner").add_argument("folder")
    sub.add_parser("status", help="show a run's status").add_argument("folder")
    sub.add_parser("list", help="recent runs of a project").add_argument("--project", required=True)
    sub.add_parser("clean", help="remove a run's build worktree").add_argument("folder")
    a = sub.add_parser("approve", help="OWNER: approve a gate, optionally with answers")
    a.add_argument("folder")
    a.add_argument("stage")
    a.add_argument("--answer", default="")
    q = sub.add_parser("answer", help="OWNER: answer the questions of the stage that stopped the run; it runs again")
    q.add_argument("folder")
    q.add_argument("text")
    o = sub.add_parser("override", help="OWNER: overrule a stage's park / drop / block verdict")
    o.add_argument("folder")
    o.add_argument("stage")
    sub.add_parser("approve-plan", help="OWNER: approve run.yaml's safety settings (gates, stops, code changes, tests, budgets)").add_argument("folder")
    for name in MODEL_COMMANDS:
        sub.choices[name].add_argument("--cli", default="", help="Claude Code CLI: installed, bundled or a path to claude.exe "
                                                                 "(default: prefs.json 'cli', which defaults to installed)")
    return ap


def confirmed(what: str) -> bool:
    """Owner commands need a person at a terminal: an agent's shell has no TTY to type into."""
    if not sys.stdin.isatty():
        ascii_out("error: this is an owner command; run it yourself in a terminal (it asks you to type yes)")
        return False
    try:
        typed = input(f"{what} Type yes to confirm: ")
    except EOFError:                                   # Windows counts NUL as a terminal; nobody typed anything
        typed = ""
    if typed.strip().lower() != "yes":
        ascii_out("not confirmed; nothing changed")
        return False
    return True


def owner_command(args) -> int:
    folder = Path(args.folder).resolve()
    run = Run(folder)
    if not confirmed(f"{args.cmd} for run {folder.name}."):
        return 2
    if args.cmd == "approve":
        if args.stage not in [s.id for s in run.config.stages if s.gate]:
            ascii_out(f"error: '{args.stage}' is not a gate in this run")
            return 2
        owner.approve_gate(folder, args.stage, args.answer)
        ascii_out(f"approved gate {args.stage}. Now run it: run \"{folder}\"")
    elif args.cmd == "answer":
        stopped = run.stopped_by()
        owner.add_answer(folder, args.text, stopped)
        ascii_out(f"answer saved; {', '.join(stopped) or 'no stopped stage'} will run again. Now: run \"{folder}\"")
    elif args.cmd == "override":
        owner.override(folder, args.stage)
        ascii_out(f"overruled {args.stage}'s verdict. Now: run \"{folder}\"")
    else:
        result = check(folder)
        if not result.ok:
            ascii_out("error: fix run.yaml first:\n  - " + "\n  - ".join(result.problems))
            return 2
        before = run.owner.approved_safety
        owner.approve_safety(folder, safety(run.config))
        changes = safety_diff(before, safety(run.config))
        ascii_out("approved safety settings:\n  - " + ("\n  - ".join(changes) if changes else "(no change)"))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    try:
        if args.cmd in OWNER_COMMANDS:
            return owner_command(args)
        if args.cmd == "check":
            result = check(Path(args.folder).resolve())
            if result.problems:
                ascii_out("run.yaml has problems:\n  - " + "\n  - ".join(result.problems))
                return 1
            if result.pending_safety:
                ascii_out("run.yaml is valid, but these safety settings need the owner's approval (approve-plan):\n  - "
                          + "\n  - ".join(result.pending_safety))
                return 3
            ascii_out("run.yaml is valid and ready to run")
            return 0
        if args.cmd == "status":
            ascii_out(summary(Run(Path(args.folder).resolve())))
            return 0
        if args.cmd == "list":
            ascii_out("\n".join(list_runs(Path(args.project).resolve())))
            return 0
        if args.cmd == "clean":
            ascii_out(remove_worktree(Run(Path(args.folder).resolve())))
            return 0
        scrub_credentials()                            # turns use the subscription login
        try:
            AGENT["cli"], described = resolve_cli(args.cli or Prefs.load().cli)
        except (ValueError, PrefsError) as exc:
            ascii_out(f"error: {exc}")
            return 2
        ascii_out(f"Claude Code CLI: {described}")
        if args.cmd in ("plan", "go"):
            project = Path(args.project).resolve()
            if not project.is_dir():
                ascii_out(f"error: no folder {project}")
                return 2
            out = Path(args.out).resolve() if args.out else default_out(project)
            folder = asyncio.run(make_run(args.request, project, out, agent(project), args.template, args.test_command))
            run = Run(folder)
            page.write(run)
            if args.cmd == "go":
                run = asyncio.run(execute(folder))
            ascii_out(summary(run))
            return 0
        run = asyncio.run(execute(Path(args.folder).resolve()))
        ascii_out(summary(run))
        return 0 if run.state["status"] in ("done", "waiting", "stopped") else 1
    except (ConfigError, SkillError, RunBusy) as exc:
        ascii_out(f"error: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
