"""Stage skills: `.claude/skills/<name>/SKILL.md` in product-desk, overridable per project in `.desk/skills/`."""

from __future__ import annotations

import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / ".claude" / "skills"
FRONT = re.compile(r"^---\s*\n.*?\n---\s*\n", re.S)


class SkillError(ValueError):
    """A stage names a skill that doesn't exist."""


def skill_path(name: str, project: Path) -> Path:
    for base in (project / ".desk" / "skills", SKILLS):
        path = base / name / "SKILL.md"
        if path.is_file():
            return path
    raise SkillError(f"no skill '{name}' in {project / '.desk' / 'skills'} or {SKILLS}")


def load_skill(name: str, project: Path) -> str:
    """The skill's instructions without its front matter."""
    return FRONT.sub("", skill_path(name, project).read_text(encoding="utf-8"), count=1).strip()
