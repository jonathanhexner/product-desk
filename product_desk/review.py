"""Code review on the desk (spec-002 R9-R12): read REVIEW.md findings, write the owner's decisions back,
build the review / fix prompts, and the Implemented gate. Plain functions over text and paths; the
HTTP routes live in `review_api.py`.

REVIEW.md layout (the standard REVIEW.md, as written by `.claude/commands/code-review.md`): findings sit under a
heading that names a severity (`### High`, `### Medium`, `### Low`; also Critical / Major / Minor), either
as table rows (`| # | Finding | Evidence | Status |`) or as bullets that start with a bold id (`- **L1** ...`).
Older REVIEW.md files (one `### §N <area> — <verdict>` heading per checklist section) are read too: a finding
tagged with its severity anywhere in a line (`**F2 (high)** ...`), and a section whose verdict is `fail` with no
High finding of its own counts as a High finding named after the section (`§7`), so it blocks `Implemented`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel

__all__ = [
    "Finding", "ReviewError", "Decision", "REVIEW_FILE", "COMMAND_FILE", "parse_findings", "blockers",
    "is_closed", "decision_status", "apply_decision", "mark_implemented", "review_prompt", "fix_prompt",
    "spec_dir_of",
]

REVIEW_FILE = "REVIEW.md"
COMMAND_FILE = Path(".claude") / "commands" / "code-review.md"
MAX_REASON = 500
Decision = Literal["accept", "waive", "fix"]

HEADING = re.compile(r"^#{2,4}\s+(.*\S)\s*$")
SEVERITY_WORDS = (("High", re.compile(r"\b(high|critical)\b", re.I)),
                  ("Medium", re.compile(r"\b(medium|major)\b", re.I)),
                  ("Low", re.compile(r"\b(low|minor)\b", re.I)))
BULLET = re.compile(r"^(\s*[-*]\s+)\*\*([A-Za-z]{1,3}-?\d+)\*\*:?\s*(.*)$")
BULLET_STATUS = re.compile(r"\s*·?\s*\*\*Status:\*\*\s*(.*)$")
INLINE = re.compile(r"\*\*([A-Za-z]{1,3}-?\d+)\s*\((high|critical|medium|major|low|minor)\)\*\*(?:\s*\[Status:\s*([^\]]*)\])?", re.I)
SECTION_FAIL = re.compile(r"^#{2,4}\s+(§\s*\d+)\s+(.*?)\s+[—–-]+\s*\**\s*fail\b[^\[]*(?:\[Status:\s*([^\]]*)\])?", re.I)
# Closed: fixed / waived / resolved / closed / done, in words or with a ✅ mark. "Accepted"
# means the owner agrees it is a real finding; it stays open until it is fixed or waived.
CLOSED = re.compile(r"^\W*(fixed|waived|resolved|closed|done)\b|✅|\bRESOLVED\b", re.I)
SPEC_STATUS = re.compile(r"^(.*?\**Status\**\s*:\s*\**\s*)([^·|\n*]+?)(\s*\**\s*(?:·|\||$))", re.M)


class ReviewError(ValueError):
    """A review request the desk can't carry out, worded for the owner; `status` is the HTTP code."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


class Finding(BaseModel):
    id: str
    severity: Literal["High", "Medium", "Low"]
    text: str
    evidence: str = ""
    ticket: str = ""
    status: str = ""
    line: int                                          # 1-based line in REVIEW.md


@dataclass
class _Place:
    """Where a finding sits, so a decision can be written back into the same place."""

    kind: Literal["row", "bullet", "inline", "section"]
    line: int                                          # 0-based
    table: Tuple[int, int] = (0, 0)                    # first and last line of the table (rows only)
    status_col: Optional[int] = None


def _cells(line: str) -> List[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _plain(cell: str) -> str:
    return cell.replace("**", "").replace("`", "").strip()


def _severity(heading: str) -> Optional[str]:
    for name, pattern in SEVERITY_WORDS:
        if pattern.search(heading):
            return name
    return None


def _table_end(lines: List[str], start: int) -> int:
    end = start
    while end + 1 < len(lines) and lines[end + 1].lstrip().startswith("|"):
        end += 1
    return end


def _inline(line: str, i: int) -> List[Tuple[Finding, _Place]]:
    """Findings tagged with their severity inside a line: `**F2 (high)** text`."""
    found = []
    tags = list(INLINE.finditer(line))
    for n, tag in enumerate(tags):
        end = tags[n + 1].start() if n + 1 < len(tags) else len(line)
        severity = _severity(tag.group(2)) or "Low"
        found.append((Finding(id=tag.group(1), severity=severity, text=_plain(line[tag.end():end]).lstrip("-: "),
                              status=(tag.group(3) or "").strip(), line=i + 1), _Place("inline", i)))
    return found


def _with_failed_sections(lines: List[str], found: List[Tuple[Finding, _Place]]) -> List[Tuple[Finding, _Place]]:
    """A checklist section marked `fail` with no High finding inside it is itself a High finding."""
    out = list(found)
    for i, line in enumerate(lines):
        fail = SECTION_FAIL.match(line)
        if not fail:
            continue
        end = next((j for j in range(i + 1, len(lines)) if HEADING.match(lines[j])), len(lines))
        if any(f.severity == "High" and i < f.line - 1 < end for f, _ in found):
            continue
        sid = fail.group(1).replace(" ", "")
        out.append((Finding(id=sid, severity="High", text=f"{_plain(fail.group(2))}: checklist verdict fail",
                            status=(fail.group(3) or "").strip(), line=i + 1), _Place("section", i)))
    return sorted(out, key=lambda fp: fp[0].line)


def _scan(lines: List[str]) -> List[Tuple[Finding, _Place]]:
    return _with_failed_sections(lines, _scan_tagged(lines))


def _scan_tagged(lines: List[str]) -> List[Tuple[Finding, _Place]]:
    out: List[Tuple[Finding, _Place]] = []
    severity: Optional[str] = None
    i = 0
    while i < len(lines):
        line = lines[i]
        head = HEADING.match(line)
        if INLINE.search(line) and not head:
            out.extend(_inline(line, i))
        elif head:
            severity = _severity(head.group(1))
        elif severity and line.lstrip().startswith("|"):
            end = _table_end(lines, i)
            out.extend(_table(lines, i, end, severity))
            i = end
        elif severity and (b := BULLET.match(line)):
            body = b.group(3)
            status = BULLET_STATUS.search(body)
            text = BULLET_STATUS.sub("", body).strip() if status else body.strip()
            out.append((Finding(id=b.group(2), severity=severity, text=_plain(text),
                                status=status.group(1).strip() if status else "", line=i + 1),
                        _Place("bullet", i)))
        i += 1
    return out


def _table(lines: List[str], start: int, end: int, severity: str) -> List[Tuple[Finding, _Place]]:
    header = [_plain(h).lower() for h in _cells(lines[start])]
    if "finding" not in header or end - start < 2:
        return []
    col = {name: header.index(name) for name in ("finding", "evidence", "ticket", "status") if name in header}
    id_col = header.index("#") if "#" in header else (header.index("id") if "id" in header else 0)
    found = []
    for i in range(start + 2, end + 1):
        cells = _cells(lines[i])

        def get(name: str) -> str:
            return _plain(cells[col[name]]) if name in col and col[name] < len(cells) else ""
        if not cells or not _plain(cells[id_col]):
            continue
        found.append((Finding(id=_plain(cells[id_col]), severity=severity, text=get("finding"),
                              evidence=get("evidence"), ticket=get("ticket"), status=get("status"), line=i + 1),
                      _Place("row", i, (start, end), col.get("status"))))
    return found


def parse_findings(text: str) -> List[Finding]:
    """Every finding in a REVIEW.md, in file order."""
    return [f for f, _ in _scan(text.splitlines())]


def is_closed(finding: Finding) -> bool:
    return bool(CLOSED.search(finding.status))


def blockers(findings: List[Finding]) -> List[Finding]:
    """High findings neither fixed nor waived: these block `Implemented` (CLAUDE.md, R12)."""
    return [f for f in findings if f.severity == "High" and not is_closed(f)]


def decision_status(decision: Decision, reason: str = "", today: Optional[date] = None) -> str:
    """The status text a decision writes; a waiver must say why."""
    day = (today or date.today()).isoformat()
    reason = " ".join(reason.split()).replace("|", "/")
    if decision == "waive":
        if not reason:
            raise ReviewError("a waiver needs a reason; type why this finding is accepted as it is")
        if len(reason) > MAX_REASON:
            raise ReviewError(f"the reason is longer than {MAX_REASON} characters")
        return f"Waived {day}: {reason}"
    if decision == "accept":
        return f"Accepted {day}" + (f": {reason}" if reason else "")
    return f"Fix requested {day}"


def apply_decision(text: str, finding_id: str, status: str) -> Tuple[str, Finding]:
    """REVIEW.md text with `status` written into the finding's status (a Status column is added if the
    table has none); returns the new text and the finding as it was."""
    lines = text.splitlines()
    hit = next(((f, p) for f, p in _scan(lines) if f.id == finding_id), None)
    if hit is None:
        raise ReviewError(f"finding {finding_id} is not in REVIEW.md any more; reload the review", 409)
    finding, place = hit
    if place.kind in ("inline", "section"):
        mark = f"[Status: {status.replace(']', ')')}]"
        if place.kind == "inline":
            lines[place.line] = INLINE.sub(lambda m: (f"**{m.group(1)} ({m.group(2)})** {mark}" if m.group(1) == finding_id
                                                      else m.group(0)), lines[place.line])
        else:
            lines[place.line] = re.sub(r"\s*\[Status:[^\]]*\]\s*$", "", lines[place.line]).rstrip() + " " + mark
    elif place.kind == "bullet":
        lines[place.line] = BULLET_STATUS.sub("", lines[place.line]).rstrip() + f" · **Status:** {status}"
    else:
        start, end = place.table
        col = place.status_col
        if col is None:                                # e.g. `| # | Finding | Ticket |`: add the column
            for i in range(start, end + 1):
                cells = _cells(lines[i])
                cells.append("Status" if i == start else ("---" if i == start + 1 else ""))
                lines[i] = "| " + " | ".join(cells) + " |"
            col = len(_cells(lines[start])) - 1
        cells = _cells(lines[place.line])
        cells += [""] * (col + 1 - len(cells))
        cells[col] = status
        lines[place.line] = "| " + " | ".join(cells) + " |"
    ending = "\n" if text.endswith("\n") else ""
    return "\n".join(lines) + ending, finding


def mark_implemented(spec_text: str, today: Optional[date] = None) -> str:
    """spec.md text with its first Status value set to `Implemented (date)`."""
    day = (today or date.today()).isoformat()
    new, count = SPEC_STATUS.subn(lambda m: f"{m.group(1)}Implemented ({day}){m.group(3)}", spec_text, count=1)
    if not count:
        raise ReviewError("spec.md has no Status line to change")
    return new


def spec_dir_of(project_root: Path, relative: str) -> Path:
    """The spec folder a request names: inside the project, holding a spec.md."""
    root = project_root.resolve()
    target = (root / relative.strip().strip("/")).resolve()
    if target == root or root not in target.parents:
        raise ReviewError(f"'{relative}' is not a spec folder inside the project")
    if not (target / "spec.md").is_file():
        raise ReviewError(f"'{relative}' has no spec.md", 404)
    return target


def review_prompt(spec_rel: str) -> str:
    """The turn the Code review button sends: the project's own `/code-review`, aimed at one spec."""
    return f"/code-review {spec_rel}"


def fix_prompt(spec_rel: str, finding: Finding) -> str:
    """The turn Fix sends. The finding text is quoted as data, since REVIEW.md is agent-written."""
    evidence = f' Evidence: "{finding.evidence}".' if finding.evidence else ""
    return (f'Fix finding {finding.id} ({finding.severity}) from {spec_rel}/{REVIEW_FILE}: "{finding.text}".'
            f"{evidence} Make the smallest change that resolves it and run the affected tests. Then set its "
            f"status in {REVIEW_FILE} to \"Fixed <date>: <what changed>\" and add a CHANGES_LOG.md entry.")
