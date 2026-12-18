---
description: Run the code-review checklist against the active spec; write REVIEW.md, add persona views, and block Implemented on any fail.
---

Apply `docs/CODE_REVIEW_CHECKLIST.md` to the active spec.

## Procedure

1. **Identify the active spec**:
   - If the owner named one, use that (the desk's Code review button sends `/code-review specs/<NNN>-<name>`).
   - Otherwise: the spec in `ROADMAP.md`'s Specs table with status `In Progress` or `Code Review`; if several, ask.
   - Say which spec dir you are reviewing before starting.

2. **Gather inputs**:
   - `git diff main...HEAD` (or the owner-named base), plus uncommitted changes (`git status`, `git diff`): every file the spec touched.
   - `git log main..HEAD`.
   - The spec's `spec.md`, `tasks.md`, `updates.md` and `brief.html`.
   - Test output: `.venv/Scripts/python -m pytest tests/` (or the affected area), run now, not remembered.

3. **Walk every section** of `docs/CODE_REVIEW_CHECKLIST.md` (§1-§9):
   - Mark each criterion `pass` / `pass-with-followup` / `fail` (or `n/a` with a reason).
   - Give `file:line` for every finding worth a ticket.
   - **Do not skip §5 (Testability), §6 (Boundary contracts) or §9 (Security).**

4. **Write `specs/<NNN>-<name>/REVIEW.md`**:
   - Header: status (`Passed` / `Blocked, N High findings`), date, base, checklist path, and who reviewed (self-review or independent).
   - Part 1: How it works (module inventory, dependency map, data flow).
   - Part 2: Findings under `### High`, `### Medium`, `### Low`, each a table `| # | Finding | Evidence | Status |`
     with ids H1, M1, L1... ("None." when empty). The desk reads these tables and writes the owner's
     Accept / Waive / Fix decisions into the Status column; keep existing statuses when re-reviewing.
   - Part 3: Verdict per area (accept / accept with follow-up / reject) and the follow-up ticket list.

5. **Part 4: Persona views**. Ask each persona subagent in `.claude/agents/` that is relevant to the change
   (architect and eng-lead always; app-designer for page or UI changes; product-designer for flows or `desk.yaml`;
   ceo when scope, cost or a decision is involved) for a ≤10-line opinion on the change and REVIEW.md.
   Append each under "Part 4: Persona views" with its verdict line (Like / Concerns / Block).
   A persona's Block is recorded but does not by itself fail the review; the checklist does.

6. **File follow-up tickets** for every `pass-with-followup` and `fail`:
   - Non-trivial feature → new spec dir `specs/NNN-<name>/` (full PRD per CLAUDE.md) and a ROADMAP row.
   - Small fix or housekeeping → a line in `TODO.md`.

7. **Block handoff** on any `fail`:
   - Report the failing criteria to the owner.
   - Do not set the spec to `Implemented` in spec.md, ROADMAP.md or CHANGES_LOG.md.
   - Offer: (a) fix the failures now, (b) waive with the owner's explicit approval (recorded in REVIEW.md), or (c) keep the spec at `Code Review` until fixed.

8. Add an updates.md entry naming REVIEW.md, and a CHANGES_LOG.md entry.

## What this command does NOT do

- It does not fix findings itself. It flags; fixing happens on the owner's say.
- It does not skip sections to be polite. Every section gets a verdict.
- It does not commit or push.

## Output

Short. The chat reply is one paragraph plus: "REVIEW.md written; N findings; M blockers; persona verdicts: ...; awaiting decision on each blocker." The full REVIEW.md is the artifact.
