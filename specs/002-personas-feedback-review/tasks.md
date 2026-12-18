# spec-002 — Tasks

**Spec:** [spec.md](spec.html) · **Status:** In Progress (approved 2026-12-18; W1-W3 built; W4 real check done 2026-12-18) · **Depends on:** spec-001 W3

Rough size (estimate, not measured): about 3-4 days.

## Design notes
- **D1:** personas are subagent files; the desk only picks which one and adds the target to the prompt.
- **D2:** feedback.md is append-only markdown with one `###` heading per entry, so it diffs cleanly and the agent can read it.
- **D3:** the review parser reads sim-bench's REVIEW.md tables (`# | Finding | Evidence | Status`); test fixtures copy a real one.

## W1 — Personas (~1 day)
- [x] T1.1 Five default persona files in `product_desk/personas/` (start from this repo's `.claude/agents/*.md`) — R1
- [x] T1.2 `PersonaRegistry` (project override first) and `personas:` in `DeskConfig` — R2
- [x] T1.3 `PersonaService.ask` / `ask_all` with cost cap; Ask menu in the page — R3 R4
- [x] T1.4 Tests `tests/test_personas.py`, persona cases in `tests/test_config.py` — R1-R4

## W2 — Feedback (~1 day)
- [x] T2.1 `FeedbackStore` in `product_desk/feedback.py` — R6 (2026-12-18; plus Remove for the owner)
- [~] T2.2 Like / Dislike / Question buttons on sections, mock regions, findings — R5 (2026-12-18: `##`/`###` sections and `[data-feedback]` regions done; review findings wait for 3.3's findings table)
- [~] T2.3 Question → persona answer appended; `feedback` reader for the navigator; revise prompt names feedback.md — R7 R8 (2026-12-18: revise prompt done; `add_answer` / `open_questions` in the store; the persona button waits for 3.1, the navigator reader is open)
- [x] T2.4 Tests `tests/test_feedback.py`, feedback case in `tests/test_readers.py`; Playwright `tests/e2e/test_feedback_e2e.py` — R5-R8 (2026-12-18; the `test_readers.py` case comes with the reader)

## W3 — Code review (~1 day)
- [x] T3.1 Check `docs/CODE_REVIEW_CHECKLIST.md` and `.claude/commands/code-review.md` against sim-bench's — R14 (2026-12-18: §1-§8 match, §9 + Part 4 are ours; command now asks for the findings table the desk reads)
- [x] T3.2 `ReviewService`: run, parse findings, decide, Implemented gate — R9-R12 (2026-12-18: functions in `review.py`, routes in `review_api.py`, page in `static/review.js`; Ask persona on a finding waits for 3.1)
- [x] T3.3 `PrdChecker` for the eight sections — R13 (2026-12-18: `prd_check.py`; `spec_glob` items carry `warning`, shown as a badge)
- [x] T3.4 Tests `tests/test_review.py`, `tests/test_prd_check.py`, `tests/test_repo_docs.py`; Playwright `tests/e2e/test_review_e2e.py` — R9-R14

## W4 — Close-out (~½ day)
- [x] T4.1 Real check on a copy of sim-bench with only its desk.yaml (no `personas:` key: the five defaults) (2026-12-18; no examples file, the repo is public) — R15
- [~] T4.2 brief.html for spec-002 (exists); ROADMAP update (done 2026-12-18); `/code-review` → REVIEW.md still to do — R15
