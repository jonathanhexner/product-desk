"""The voice door (spec-006): a small MCP server ChatGPT can call while the owner drives.

A separate process from the desk, on its own 127.0.0.1 port, published by Tailscale Funnel on port 8443 only.
The path carries a long secret (`/voice/<secret>/mcp`), kept in `~/.product_desk/secrets.json`. Tools only read,
add a request to `.desk/inbox.md`, or answer a decision card (owner r23): never start runs, merges or edits.

    python -m product_desk.voice [--port 8767] [--funnel]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from product_desk.phone import SECRETS, PhoneError, find_tailscale, read_tailnet
from product_desk.prefs import Prefs
from product_desk.projects import Project, ProjectError, ProjectRegistry
from product_desk.status import StatusError, StatusStore

__all__ = ["VoiceDesk", "build_server", "voice_secret", "INBOX"]

logger = logging.getLogger(__name__)

INBOX = ".desk/inbox.md"
FUNNEL_PORT = 8443


def voice_secret(path: Path = SECRETS) -> str:
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not data.get("voice_secret"):
        data["voice_secret"] = secrets.token_urlsafe(32)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data["voice_secret"]


def _git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20, encoding="utf-8")
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


class VoiceDesk:
    """What the voice tools can see and do, over the owner's registered projects. Plain text answers, short."""

    def __init__(self, registry: ProjectRegistry, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self.registry = registry
        self.now = now

    def project(self, name: str) -> Project:
        name = (name or "").strip().lower()
        projects = self.registry.all()
        if not name and self.registry.selected:
            return self.registry.selected
        for p in projects:
            if name in (p.id.lower(), p.name.lower()):
                return p
        hits = [p for p in projects if name and name in p.name.lower()]
        if len(hits) == 1:
            return hits[0]
        raise ProjectError(f"no project called '{name}'; projects: {', '.join(p.name for p in projects)}")

    def _store(self, p: Project) -> StatusStore:
        return StatusStore(p.root, self.registry.reload(p.id).config.status_dir)

    def projects(self) -> str:
        return "Projects: " + "; ".join(p.name for p in self.registry.all())

    def project_status(self, project: str = "") -> str:
        p = self.project(project)
        cfg = self.registry.reload(p.id).config
        store = self._store(p)
        lines = [f"{p.name}."]
        for fid in store.ids():
            try:
                s = store.load(fid)
            except StatusError:
                continue
            answered = store.answered(fid, s)
            waiting = [d for d in s.decisions if d.id not in answered]
            step = f" Step {s.step + 1} of {len(cfg.lifecycle)}: {cfg.lifecycle[s.step]}." if s.step is not None and s.step < len(cfg.lifecycle) else ""
            lines.append(f"Feature {s.title}: {s.headline}{step}" + (f" Now: {s.now}" if s.now else ""))
            for n in s.next[:3]:
                lines.append(f"  Next, {'you' if n.who == 'you' else 'Claude' if n.who == 'claude' else 'someone else'}: {n.what}.")
            if waiting:
                lines.append(f"  {len(waiting)} decision(s) waiting for you.")
        log = _git(p.root, "log", "-5", "--format=%ar: %s")
        if log:
            lines.append("Latest commits: " + " | ".join(log.splitlines()))
        if len(lines) == 1:
            lines.append("No feature pages yet.")
        return "\n".join(lines)

    def whats_new(self, hours: int = 24) -> str:
        since = self.now() - timedelta(hours=max(1, min(hours, 24 * 14)))
        out = []
        for p in self.registry.all():
            log = _git(p.root, "log", f"--since={since.isoformat()}", "--format=%s")
            changed = []
            for fid in self._store(p).ids():
                path = self._store(p).dir / f"{fid}.json"
                if datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) >= since:
                    try:
                        changed.append(self._store(p).load(fid).title)
                    except StatusError:
                        pass
            if log or changed:
                commits = log.splitlines()
                out.append(f"{p.name}: {len(commits)} commit(s)" + (f", latest: {commits[0]}" if commits else "")
                           + (f". Feature pages updated: {', '.join(changed)}" if changed else ""))
        return "\n".join(out) if out else f"Nothing new in the last {hours} hours."

    def open_decisions(self, project: str = "") -> str:
        targets = [self.project(project)] if project else self.registry.all()
        out = []
        for p in targets:
            store = self._store(p)
            for fid in store.ids():
                try:
                    s = store.load(fid)
                except StatusError:
                    continue
                answered = store.answered(fid, s)
                for d in s.decisions:
                    if d.id in answered:
                        continue
                    opts = "; ".join(f"option {o.id}: {o.label}" + (" (recommended)" if o.recommended else "") for o in d.options)
                    out.append(f"{p.name}, feature {fid}, decision {d.id}: {d.question} {d.why} {opts}".strip())
        return "\n".join(out) if out else "No decisions are waiting for you."

    def answer_decision(self, project: str, feature: str, decision: str, choice: str, note: str = "") -> str:
        p = self.project(project)
        store = self._store(p)
        s = store.load(feature)
        d = next((x for x in s.decisions if x.id == decision), None)
        if d is None:
            raise StatusError(f"feature {feature} has no decision {decision}")
        # Spoken answers often name the option by its label; map it to the id.
        match = next((o.id for o in d.options if choice.strip().lower() in (o.id.lower(), o.label.lower())), choice.strip())
        store.answer(feature, decision, match, (note + " (by voice)").strip())
        return f"Saved: {d.question} -> {match}. Claude reads it on its next turn."

    def add_request(self, project: str, text: str) -> str:
        p = self.project(project)
        text = " ".join(text.split())[:2000]
        if not text:
            return "Nothing to add."
        path = p.root / INBOX
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = self.now().astimezone().strftime("%Y-%m-%d %H:%M")
        new = not path.is_file()
        with path.open("a", encoding="utf-8") as f:
            if new:
                f.write("# Requests from the owner (voice and phone)\n\nClaude: pick these up, then tick them.\n\n")
            f.write(f"- [ ] {stamp} (voice) {text}\n")
        return f"Added to {p.name}'s inbox: {text}"


def build_server(desk: VoiceDesk, secret: str, hosts: List[str]):
    """The MCP app (streamable HTTP, stateless) at /voice/<secret>/mcp."""
    from mcp.server.mcpserver import MCPServer
    from mcp.server.transport_security import TransportSecuritySettings

    server = MCPServer("product-desk", instructions=(
        "The owner's software projects, run by Claude Code on the owner's PC. Use these tools to answer questions "
        "about what's new, where each project stands, what is stuck and which decisions wait. Answer briefly, "
        "for listening while driving. You can save an answer to a decision or add a request; you cannot start work."))

    def safe(fn):
        def run(*a, **kw):
            try:
                return fn(*a, **kw)
            except (ProjectError, StatusError, ValueError) as exc:
                return f"Could not do that: {exc}"
        run.__name__, run.__doc__ = fn.__name__, fn.__doc__
        return run

    @server.tool()
    def list_projects() -> str:
        """The owner's projects."""
        return safe(desk.projects)()

    @server.tool()
    def project_status(project: str = "") -> str:
        """Where a project stands: features in flight, their step, what is happening now, next steps, waiting decisions, latest commits."""
        return safe(desk.project_status)(project)

    @server.tool()
    def whats_new(hours: int = 24) -> str:
        """What changed across all projects in the last N hours (commits, feature pages updated)."""
        return safe(desk.whats_new)(hours)

    @server.tool()
    def open_decisions(project: str = "") -> str:
        """Decisions waiting for the owner, with their options; all projects when no project is given."""
        return safe(desk.open_decisions)(project)

    @server.tool()
    def answer_decision(project: str, feature: str, decision: str, choice: str, note: str = "") -> str:
        """Save the owner's answer to a waiting decision (choice = option id or label, or free text when allowed)."""
        return safe(desk.answer_decision)(project, feature, decision, choice, note)

    @server.tool()
    def add_request(project: str, text: str) -> str:
        """Add a request or idea from the owner to the project's inbox for Claude to pick up."""
        return safe(desk.add_request)(project, text)

    allowed = [h for host in hosts for h in (host, f"{host}:{FUNNEL_PORT}")] + ["127.0.0.1", "127.0.0.1:*", "localhost:*"]
    return server.streamable_http_app(
        streamable_http_path=f"/voice/{secret}/mcp", stateless_http=True, json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=allowed,
                                                     allowed_origins=["https://chatgpt.com", "https://chat.openai.com"]))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="product_desk.voice", description="The voice door for ChatGPT (spec-006).")
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--funnel", action="store_true", help=f"publish it with tailscale funnel on port {FUNNEL_PORT}")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    prefs = Prefs.load()
    registry = ProjectRegistry(prefs)
    hosts = list(prefs.phone.hosts) if prefs.phone else []
    secret = voice_secret()
    if args.funnel:
        try:
            exe = find_tailscale()
            hosts = hosts or [read_tailnet(subprocess.run([exe, "status", "--json"], capture_output=True, text=True).stdout).host]
            r = subprocess.run([exe, "funnel", "--bg", f"--https={FUNNEL_PORT}", f"http://127.0.0.1:{args.port}"],
                               capture_output=True, text=True, timeout=20)
            if r.returncode != 0:
                logger.error("tailscale funnel: %s", (r.stderr or r.stdout).strip())
                return 2
        except (PhoneError, subprocess.TimeoutExpired) as exc:
            logger.error("tailscale funnel: %s", exc)
            return 2
    for h in hosts:
        logger.info("voice door: https://%s:%d/voice/<secret>/mcp (secret in %s)", h, FUNNEL_PORT, SECRETS)
    import uvicorn
    uvicorn.run(build_server(VoiceDesk(registry), secret, hosts), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
