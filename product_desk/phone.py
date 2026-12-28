"""Phone access through Tailscale (spec-005): find this PC's tailnet name, keep one launch token, start `tailscale serve`.

The desk itself still binds 127.0.0.1. `tailscale serve` proxies https://<pc>.<tailnet>.ts.net to it for the
owner's own devices only; `LocalOnly` checks the Tailscale user the proxy adds.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

__all__ = ["PhoneError", "Tailnet", "find_tailscale", "read_tailnet", "stable_token", "serve"]

logger = logging.getLogger(__name__)

SECRETS = Path(os.environ.get("PRODUCT_DESK_HOME") or (Path.home() / ".product_desk")) / "secrets.json"
WINDOWS_PATH = Path("C:/Program Files/Tailscale/tailscale.exe")

Runner = Callable[[List[str]], subprocess.CompletedProcess]


class PhoneError(RuntimeError):
    """A phone-setup problem, worded for the owner."""


@dataclass(frozen=True)
class Tailnet:
    host: str          # "pc-name.tailnet.ts.net"
    login: str         # the Tailscale user signed in on this PC


def find_tailscale() -> str:
    found = shutil.which("tailscale") or (str(WINDOWS_PATH) if WINDOWS_PATH.is_file() else None)
    if not found:
        raise PhoneError("Tailscale is not installed on this PC (tailscale.com/download)")
    return found


def _run(cmd: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20)


def read_tailnet(status_json: str) -> Tailnet:
    """Parse `tailscale status --json` into this PC's name and the signed-in login."""
    data = json.loads(status_json)
    me = data.get("Self") or {}
    host = (me.get("DNSName") or "").rstrip(".").lower()
    user = (data.get("User") or {}).get(str(me.get("UserID")), {})
    login = (user.get("LoginName") or "").lower()
    if data.get("BackendState") not in (None, "Running") or not host or not login:
        raise PhoneError("Tailscale is not signed in on this PC; open the Tailscale app and sign in")
    return Tailnet(host, login)


def stable_token(path: Path = SECRETS) -> str:
    """One launch token kept across restarts, so the phone's saved link keeps working."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not data.get("desk_token"):
        data["desk_token"] = secrets.token_urlsafe(24)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info("new desk token saved in %s", path)
    return data["desk_token"]


def serve(port: int, run: Runner = _run, exe: Optional[str] = None) -> Tailnet:
    """Point `tailscale serve` at the desk's port and return the tailnet name to put in prefs."""
    exe = exe or find_tailscale()
    status = run([exe, "status", "--json"])
    if status.returncode != 0:
        raise PhoneError("Tailscale is not running on this PC; open the Tailscale app")
    tailnet = read_tailnet(status.stdout)
    try:
        result = run([exe, "serve", "--bg", str(port)])
    except subprocess.TimeoutExpired as exc:
        # Serve not yet enabled for the tailnet: the CLI prints a link and waits.
        text = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        raise PhoneError("Serve is not enabled on your tailnet yet. " + text.strip()) from exc
    if result.returncode != 0:
        raise PhoneError("tailscale serve failed: " + (result.stderr or result.stdout).strip())
    return tailnet
