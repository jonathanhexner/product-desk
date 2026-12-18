"""The run's test command, run by the desk itself: an argument list, no shell, in the worktree, with a time limit.
Stages never get a shell (self-review finding: a prefix check let `pytest && anything` through)."""

from __future__ import annotations

import shlex
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

from product_desk.pipeline.config import ConfigError

TAIL_LINES = 40


@dataclass
class TestResult:
    passed: bool
    exit_code: int
    seconds: float
    tail: str                                          # the last lines of output, for the stages and the page

    def as_dict(self) -> dict:
        return asdict(self)

    def line(self) -> str:
        last = next((ln for ln in reversed(self.tail.splitlines()) if ln.strip()), "")
        return f"{'passed' if self.passed else 'FAILED'} (exit {self.exit_code}, {self.seconds:.0f} s): {last[:120]}"


def argv(command: str) -> List[str]:
    """Split like a Windows command line, without a shell; no pipes, chains or redirections allowed."""
    if any(ch in command for ch in "&|;<>`") or "$(" in command:
        raise ConfigError(f"the test command must be one plain command, without &, |, ;, <, >, ` or $(: {command}")
    parts = [p[1:-1] if len(p) > 1 and p[0] == p[-1] == '"' else p for p in shlex.split(command, posix=False)]
    if not parts:
        raise ConfigError("the test command is empty")
    return parts


def check_command(command: str, project: Path) -> None:
    """The test command must be plain and its program must exist (absolute, in the project, or on PATH)."""
    program = argv(command)[0]
    relative = not Path(program).is_absolute() and ("/" in program or "\\" in program)
    found = (project / program).is_file() if relative else (Path(program).is_file() or shutil.which(program))
    if not found:
        raise ConfigError(f"the test command can't run: '{program}' not found. Use a full path, "
                          'e.g. "D:/my-project/.venv/Scripts/python -m pytest"')


def run(command: str, cwd: Path, project: Path, timeout_s: float = 900.0) -> TestResult:
    """Run in `cwd` (the worktree); a relative program path is taken from the project, which a build can't change."""
    args = argv(command)
    if not Path(args[0]).is_absolute() and ("/" in args[0] or "\\" in args[0]):
        args[0] = str((project / args[0]).resolve())
    start = time.monotonic()
    try:
        done = subprocess.run(args, cwd=cwd, shell=False, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout_s)
    except FileNotFoundError:
        return TestResult(False, -1, 0.0, f"test command not found: {args[0]}")
    except subprocess.TimeoutExpired:
        return TestResult(False, -1, time.monotonic() - start, f"tests took longer than {timeout_s:.0f} s")
    output = (done.stdout or "") + ("\n" + done.stderr if done.stderr else "")
    tail = "\n".join(output.strip().splitlines()[-TAIL_LINES:])
    return TestResult(done.returncode == 0, done.returncode, time.monotonic() - start, tail)
