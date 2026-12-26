# CLAUDE.md

Rules for Claude Code in this repo. Full context for new sessions: `HANDOFF.md`, then `ROADMAP.md`.

## On start
1. Read `ROADMAP.md` (stages, gates, every spec).
2. Read the active spec's `updates.md` (newest entry first).

## Ask once, then build (owner opted in 2026-12-20; plan: docs/AUTONOMOUS_DESK.md)
- Gather every open decision into one decision sheet (a page with one-tap multiple-choice questions and diagrams) before a run of work; then work on alone.
- A question that comes up mid-work: take the recommended option, log it as assumed in `arch/adr/README.md`, show it in the daily update.
- Stop and ask only for the irreversible: going public, pushing or merging outside the merge policy, deleting real data, spending over the daily cap, legal or privacy text, or an end goal that is truly unclear.
- Keep each feature's page current: `.desk/status/<id>.json` (the owner's taps land in `<id>.answers.json`; never write that file).

## Every ask comes with a decision brief (mandatory; owner, 2026-12-26)
- The owner is head of engineering, CEO and product lead in one. Anything you ask him to approve, decide or review comes with a **decision brief**: comprehensive yet concise and precise, so he has the context to make the right call. Never ask from bare text.
- The brief answers all three hats. **Product:** what users see and do differently, on a mock or before/after screenshots of a sample trip or fixture, with exactly what's being approved highlighted. **Engineering:** how it works (flowchart, data or class diagram), what can break, test evidence, and whether it's reversible and how fast. **Business:** why now, what it costs (money, time, risk), what it unlocks or blocks.
- It opens with the verdict and the ask in one sentence, then two maps (where it sits in the user journey; build progress with "you are here"), then an "Approve means / doesn't mean" box, then options with consequences and one recommendation. Real numbers, no internal IDs (file paths only in a "For the developer" footer), one answer place.
- Checklist and the three checks before he sees it (his-eyes read, accuracy against the code, phone and dark layout): `docs/DECISION_GUIDES.md`. In `.desk/status/<id>.json` the brief is the first entry in `links`, with its diagrams and shots in `views` and `shots`. A decision without a brief isn't ready to show.
- Before asking, read the answers file. If he already answered, report what was done instead.
- Why: on 2026-12-26 he was asked to approve a clean-up from a text card and couldn't tell what it meant, and said this context "is the heart of the product development tool".

## Views stay true (mandatory)
- `arch/views.yaml` lists the modules and the views. A change to a module updates every view covering it.
- `python -m product_desk.views generate .` rewrites the generated views; `check .` must pass; after the commit, `stamp . <ids>` and commit `arch/views.yaml`.
- A new module gets a line in `modules:` and at least one view.

## Spec before code (mandatory)
- No code without `specs/NNN-<name>/spec.md` + `tasks.md` (+ `brief.html` for owner-facing specs). The spec passes the three PRD reviewers (clarity, fit, reuse and tests) instead of waiting for the owner, unless it is irreversible by the rule above.
- Every spec dir has `updates.md`: dated log, newest first, with a "How it was verified" table (claim → evidence).
- Status: `Draft` → `In Progress` → `Code Review` → `Implemented`. No `Implemented` without `REVIEW.md` (no High findings) and an updates.md entry naming the evidence.
- Every new spec gets a row in `ROADMAP.md`'s Specs table.
- Mark open questions `[NEEDS CLARIFICATION]`; resolve them before code.

## PRD format: spec.md has eight sections, in order
1. Objective, max 3 lines.
2. Requirements, max 15 rows: `# | Status | Requirement | How we know it works`; each check names a test (`tests/x.py::test_y`) or a real result ("real: ..."). Then a Definition of done.
3. Plan: mermaid flowchart; each step names its modules and ends on a check node naming requirement ids.
3a. `## 3a. Architecture`: mermaid flowchart of the planned components, processes and data flow: what talks to what, over which channel (HTTP, WebSocket, subprocess, files, external API).
4. Class diagram: mermaid, `direction TB`; green new `fill:#E3F3E5,stroke:#3E8A4B`, amber changed `fill:#FFF1D6,stroke:#C98A1B`; ✚ / ✎ / ✖ before each member; `<<page>>` / `<<API>>` stereotypes.
4a. `## 4a. Code sketches`: 2-4 short snippets of planned key signatures or logic, each labelled "sketch, not final"; Python with type hints.
5. New files: `File | Class | Responsibility | Methods | Attributes | Status`.
6. Modified files: `File | Class / function | Today | After this spec | Req | Status`.

The "3a / 4a" numbering keeps sim-bench's `prd_lint.py` passing (it checks only sections 1-6; keep the
architecture flowchart out of section 4, whose mermaid blocks it lints as class diagrams).
Then decisions, risks, non-goals. Colour = type of change only; progress = ● done · ◐ partly · ○ planned.

## Personas
- Persona files live in `.claude/agents/`: `ceo`, `eng-lead` (L2), `architect` (L3), `app-designer` (L4), `product-designer` (L4); each owns its brief layer.
- Ask one with "ask the architect about X"; it reads only and answers with a verdict (Like / Concerns / Block), likes, concerns + fixes, questions.

## Code review
- `/code-review` per `docs/CODE_REVIEW_CHECKLIST.md` → `specs/NNN-<name>/REVIEW.md` (parts 1-3 + Part 4 persona views); any `fail` blocks `Implemented`.

## Layered brief (brief.html)
Interactive page per spec: CEO layer always visible (status chips, what / why, dated timeline, recommendation + 2-3 option cards, 3-4 key numbers); role tabs L2 head of SW engineering, L3 architect, L4 app designer, L4 product designer, deep links `#eng #arch #app #prod #all`; nested `<details>`; inline SVG inside tabs (not mermaid); no photos, no base64. Keep it in step with spec.md.

## Lint and render (sim-bench's tools until this repo has its own)
```bash
D:/sim-bench/.venv/Scripts/python D:/sim-bench-117/scripts/md2html.py <abs path to .md> [more.md ...]
D:/sim-bench/.venv/Scripts/python D:/sim-bench-117/scripts/prd_lint.py <abs path to spec.md> --render
```
- Always pass absolute paths. The `.html` next to a `.md` is generated; never hand-edit it.
- `prd_lint.py` checks file tables against `D:/sim-bench-117`, not this repo; see spec-001 `updates.md` for the
  call that lints against this repo's root.

## Code
- Python 3.10+, type hints, full imports (no relative), logging over prints. Package: `product_desk`.
- Venv at `.venv/` (Python 3.13): always `.venv/Scripts/python`, never bare `python`.
- Start: `scripts/desk.bat [project]` (entry `product_desk/__main__.py`, app `product_desk/app.py`). Tests: `.venv/Scripts/python -m pytest -q` (includes the browser tests in `tests/e2e/`; first time: `.venv/Scripts/python -m playwright install chromium`; set `DESK_E2E_SHOTS=<folder>` to save screenshots).
- Tests must run on Windows; ASCII-only CLI output. No feature without a test.
- Nothing project-specific in `product_desk/`; it belongs in the project's `.desk/desk.yaml`.
- Local only: bind `127.0.0.1`; never `bypassPermissions`.

## After every change
Append to `CHANGES_LOG.md`: date, tag ([FEATURE]/[BUGFIX]/[REFACTOR]/[DOCS]/[TEST]/[CONFIG]/[PERF]), files, change, reason.

## Talking to the owner
- Responses ≤150 lines; longer goes in a file and gets linked.
- Plain words; define any jargon in one clause. Diagrams over prose. Lead with the answer.
- Commits on feature branches are fine. Pushes and merges follow the merge policy (default: the agent judges; a merge with a migration, settings, deleted data, public text or security changes waits for the owner's tap). Until CI and the policy exist on GitHub, ask before pushing.
