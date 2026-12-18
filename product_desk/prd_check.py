"""PRD format check (spec-002 R13): name the required spec.md sections that are missing.

The eight sections come from CLAUDE.md "PRD format". A section counts when a `##` heading carries its
number and name, e.g. `## 3a. Architecture`; the number may be left off (`## Architecture`).
"""

from __future__ import annotations

import re
from typing import List, Tuple

__all__ = ["SECTIONS", "missing_sections", "warning"]

# (number, name) in the order CLAUDE.md lists them.
SECTIONS: Tuple[Tuple[str, str], ...] = (
    ("1", "Objective"),
    ("2", "Requirements"),
    ("3", "Plan"),
    ("3a", "Architecture"),
    ("4", "Class diagram"),
    ("4a", "Code sketches"),
    ("5", "New files"),
    ("6", "Modified files"),
)
H2 = re.compile(r"^##\s+(?:(\d+[a-z]?)\.?\s+)?(.*?)\s*#*\s*$", re.M)
FENCE = re.compile(r"^```.*?^```", re.M | re.S)


def missing_sections(text: str) -> List[str]:
    """`["3a. Architecture", ...]` for each required section with no `##` heading; [] when all are there."""
    text = FENCE.sub("", text)                         # a "## x" line inside a code block is not a heading
    found = {name.strip().lower() for _, name in H2.findall(text)}
    return [f"{num}. {name}" for num, name in SECTIONS if not any(h.startswith(name.lower()) for h in found)]


def warning(text: str) -> str:
    """One line for the navigator badge, or "" when the spec has every section."""
    missing = missing_sections(text)
    return f"PRD format: missing {', '.join(missing)}" if missing else ""
