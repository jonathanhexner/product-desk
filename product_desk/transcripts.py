"""Index of the desk's chat sessions per project (R12).

Only an index lives here (id, title, dates) in `~/.product_desk/sessions/<project>.json`; the
transcripts themselves stay with the Agent SDK, which continues a session through `resume`.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

MAX_SESSIONS = 200                                     # per project; the oldest drop off the index
TITLE_CHARS = 80
HISTORY_MESSAGES = 40                                  # past messages shown when a session is opened
HISTORY_CHARS = 4000
# The SDK's ids are UUIDs; anything else never reaches the agent's command line.
SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
PROJECT_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

MessagesReader = Callable[[str, Path], List[Any]]


class SessionEntry(BaseModel):
    id: str
    title: str
    started: str                                       # ISO 8601, UTC
    updated: str


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_title(prompt: str) -> str:
    """The first prompt, on one line and cut to fit a list row."""
    text = " ".join(prompt.split())
    return text if len(text) <= TITLE_CHARS else text[:TITLE_CHARS - 3].rstrip() + "..."


def valid_session_id(session_id: str) -> bool:
    return bool(SESSION_ID.match(session_id or ""))


class TranscriptStore:
    """One JSON file per project, newest session first; a broken file reads as empty, never as an error."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _file(self, project_id: str) -> Path:
        if not PROJECT_ID.match(project_id):
            raise ValueError(f"not a project id: {project_id!r}")
        return self.root / f"{project_id}.json"

    def sessions(self, project_id: str) -> List[SessionEntry]:
        path = self._file(project_id)
        if not path.is_file():
            return []
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            entries = [SessionEntry.model_validate(item) for item in raw.get("sessions", [])]
        except (OSError, json.JSONDecodeError, ValidationError, AttributeError) as exc:
            logger.warning("session index %s unreadable, starting a new one: %s", path, exc)
            return []
        return sorted(entries, key=lambda e: e.updated, reverse=True)      # stable: ties keep file order

    def get(self, project_id: str, session_id: str) -> Optional[SessionEntry]:
        return next((e for e in self.sessions(project_id) if e.id == session_id), None)

    def add(self, project_id: str, session_id: str, title: str) -> SessionEntry:
        """Record a session, or mark a known one as used now; a known session keeps its first title."""
        if not valid_session_id(session_id):
            raise ValueError(f"not a session id: {session_id!r}")
        entries = self.sessions(project_id)
        stamp = now_iso()
        entry = next((e for e in entries if e.id == session_id), None)
        if entry is None:
            entry = SessionEntry(id=session_id, title=make_title(title) or "(untitled)", started=stamp, updated=stamp)
        else:
            entry.updated = stamp
            entries.remove(entry)
        entries.insert(0, entry)                       # front of the file: wins ties of the same second
        self._save(project_id, entries[:MAX_SESSIONS])
        return entry

    def _save(self, project_id: str, entries: List[SessionEntry]) -> None:
        path = self._file(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"sessions": [e.model_dump() for e in entries]}, indent=2), encoding="utf-8")
        tmp.replace(path)


def sdk_messages(session_id: str, project_root: Path) -> List[Any]:
    """The session's transcript as the SDK keeps it (read from `~/.claude/projects/`)."""
    from claude_agent_sdk import get_session_messages
    return list(get_session_messages(session_id, directory=str(project_root)))


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def past_messages(messages: List[Any], limit: int = HISTORY_MESSAGES) -> List[Dict[str, str]]:
    """The last `limit` user / assistant texts of a transcript; tool calls and results are left out."""
    out: List[Dict[str, str]] = []
    for m in messages:
        role = getattr(m, "type", "")
        body = getattr(m, "message", None)
        content = body.get("content") if isinstance(body, dict) else None
        text = _text_of(content).strip()
        if role not in ("user", "assistant") or not text:
            continue
        if len(text) > HISTORY_CHARS:
            text = text[:HISTORY_CHARS] + "\n[...]"
        if out and out[-1]["role"] == role == "assistant":
            out[-1]["text"] += "\n" + text             # one reply split around tool calls reads as one
        else:
            out.append({"role": role, "text": text})
    return out[-limit:]
