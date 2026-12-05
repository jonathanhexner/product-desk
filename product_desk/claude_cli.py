"""Which Claude Code CLI the agent runs: the one installed on this PC (default) or the copy bundled with the SDK."""

from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

INSTALLED = "installed"
BUNDLED = "bundled"
# npm's Windows wrapper: "%dp0%\node_modules\@anthropic-ai\claude-code\bin\claude.exe"   %*
WRAPPED_EXE = re.compile(r'"%dp0%\\?([^"]+?\.exe)"', re.I)


def exe_behind_wrapper(wrapper: Path) -> Optional[Path]:
    """The real claude.exe a .cmd / .bat wrapper starts (the SDK won't start batch files)."""
    try:
        text = wrapper.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = WRAPPED_EXE.search(text)
    if not m:
        return None
    exe = wrapper.parent / m.group(1).lstrip("\\/")
    return exe if exe.is_file() else None


def find_installed() -> Optional[Path]:
    """The installed CLI: a claude.exe on PATH, else the exe behind npm's claude.cmd, else a plain `claude`."""
    for name in ("claude.exe", "claude.cmd", "claude.bat", "claude"):
        found = shutil.which(name)
        if not found:
            continue
        path = Path(found)
        if path.suffix.lower() in (".cmd", ".bat"):
            exe = exe_behind_wrapper(path)
            if exe is not None:
                return exe
            continue
        if path.suffix.lower() in ("", ".exe") and path.is_file():
            if path.suffix == "" and (path.with_suffix(".cmd").is_file() or path.with_suffix(".exe").is_file()):
                continue                               # npm's sh shim for Git Bash; the .cmd / .exe is handled above
            return path
    return None


def resolve(setting: str = INSTALLED) -> Tuple[Optional[str], str]:
    """(cli_path for ClaudeAgentOptions, a description). None means the SDK's bundled copy."""
    setting = (setting or INSTALLED).strip()
    if setting == BUNDLED:
        return None, "bundled with the SDK"
    if setting == INSTALLED:
        found = find_installed()
        if found is None:
            logger.warning("no installed Claude Code CLI found on PATH; using the copy bundled with the SDK")
            return None, "bundled with the SDK (no installed CLI found on PATH)"
        return str(found), f"installed: {found}"
    path = Path(setting).expanduser()
    if path.suffix.lower() in (".cmd", ".bat"):
        exe = exe_behind_wrapper(path)
        if exe is None:
            raise ValueError(f"cli '{setting}': a batch wrapper whose claude.exe couldn't be found")
        return str(exe), f"from {setting}: {exe}"
    if not path.is_file():
        raise ValueError(f"cli '{setting}': no such file (use 'installed', 'bundled' or a path to claude.exe)")
    return str(path), f"path: {path}"
