"""Roles (W6, R14): a brief opens at the anchor that `desk.yaml`'s `roles` gives the owner's role.

The anchor is set inside the served brief, before its own scripts run, so it works however the brief
is opened: from the navigator, a pinned item, or a link inside another document. A link that already
names an anchor (`brief.html#arch`) keeps it.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import PurePosixPath
from typing import Dict, Optional

logger = logging.getLogger(__name__)

BRIEF_NAME = "brief.html"                              # the desk's layered-brief convention, not a project name
ANCHOR = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_HEAD = re.compile(r"<head(\s[^>]*)?>", re.IGNORECASE)
_DOCTYPE = re.compile(r"^\s*<!doctype[^>]*>", re.IGNORECASE)


def is_brief(path: str) -> bool:
    return PurePosixPath(path.replace("\\", "/")).name.lower() == BRIEF_NAME


def role_anchor(roles: Dict[str, str], role: Optional[str]) -> Optional[str]:
    """The anchor for `role`, or None when no role is picked, the project lacks it, or the anchor is unsafe."""
    if not role or role not in roles:
        return None
    anchor = str(roles[role]).lstrip("#")
    if not ANCHOR.match(anchor):
        logger.warning("desk.yaml roles.%s: anchor %r ignored (letters, digits, - and _ only)", role, anchor)
        return None
    return anchor


def inject_role_anchor(html: str, anchor: str) -> str:
    """Set `location.hash` first thing in the page when the link gave none; the file on disk is untouched."""
    tag = f"<script>if(!location.hash){{location.hash={json.dumps(anchor)};}}</script>"
    match = _HEAD.search(html) or _DOCTYPE.search(html)          # after the doctype, so no quirks mode
    if match:
        return html[:match.end()] + tag + html[match.end():]
    return tag + html
