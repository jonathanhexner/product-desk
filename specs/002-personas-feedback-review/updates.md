# spec-002 — Progress & verification updates

Newest first.

## 2026-12-18 — W1 personas built (feature 3.1, Ask a persona)

**Status:** In Progress. T1.1-T1.4 done on branch `spec002/personas` (not merged). R1-R4 ●.

What the owner gets: under the chat box, a persona picker (CEO, Eng lead, Architect, App designer, Product designer, "All 5 (cap $1.00)") and an **Ask persona** button. It asks about the section picked in Ask mode, or else the whole open document; text in the chat box is the question (optional). Answers show in the chat as cards side by side (sideways scroll in a narrow chat): verdict chip (Like / Concerns / Block), why, likes, concerns with their fixes, questions, cost, and the full answer folded.

How it works:
- Each persona turn is its own short Claude Code process, run as the persona's subagent (`--agent <name>`, its file passed as the agent definition), not a turn in the project's chat. So it doesn't block or clutter the chat session.
- Read-only by three locks: only Read / Grep / Glob exist in the turn (`tools`), write and command tools are disallowed, and `ReadOnlyGuard` (permissions.py) denies anything else both as `can_use_tool` and as a PreToolUse hook on every tool (a settings allow-rule can skip `can_use_tool`, not the hook). Permission mode is always `default` for personas, whatever the owner's pref.
- Cap: one click (one persona or all five) has $1.00. "Ask all" asks one persona after another; each gets what is left as `max_budget_usd`; under $0.02 left, the rest are listed "not asked: $1.00 cap reached". Stop on the run cancels it.
- Files: project `.claude/agents/<agent>.md` first, else the desk's default in `product_desk/personas/` (copies of this repo's five, with product-desk-only lines made generic). `desk.yaml` `personas:` maps role to `{agent, anchor}`; the default is the five roles.

Differences from the spec sketch: routes are `/api/personas/ask`, `/api/personas/ask_all`, `/api/personas/stop` (not `/api/ask`); `PersonaService.ask` takes a `Persona` and returns a parsed `PersonaAnswer`; "Ask all" runs one after another, not in parallel, so the cap can stop it.

### How it was verified

| Claim | Evidence |
|---|---|
| Full suite green on Windows | `PYTHONPATH=D:/pd-wt/s2-personas .venv/Scripts/python -m pytest -q` → 240 passed (2026-12-18), 18 new |
| R1 default files are valid read-only subagents | `tests/test_personas.py::test_defaults_are_valid_agents` |
| R2 project file overrides default; bad mapping names the key | `tests/test_personas.py::test_project_agent_overrides_default`, `::test_mapping_to_missing_agent_names_the_key`, `::test_broken_agent_file_is_plain`; `tests/test_config.py::test_bad_persona_is_named` (`../` agent names refused) |
| R3 prompt names target, section, anchor, agent; options read-only | `tests/test_personas.py::test_ask_names_target_and_agent`, `::test_whole_document_prompt` |
| Personas can't write | `tests/test_personas.py::test_persona_turn_is_read_only`: Edit, Write, Bash, MultiEdit, NotebookEdit, WebFetch denied by `can_use_tool` and by the hook; a Write inside a turn is denied and named on the card; file unchanged |
| R4 one view each; stops at the cap | `tests/test_personas.py::test_ask_all_one_view_each`, `::test_ask_all_stops_at_cap` (budgets passed $1.00, $0.55, $0.10; last two skipped; `error_max_budget_usd` shown as "stopped at the $1.00 cap"), `::test_busy_then_stop` |
| Routes: list, ask, refuse outside paths, unknown role, foreign origin | `tests/test_personas.py::test_routes_list_ask_and_refuse` |
| In a real browser | `tests/e2e/test_personas_e2e.py` (3 tests, Chromium): picker lists 5 + All; no document gives a plain message; one persona about the whole document gives a card with verdict, fix, questions, cost; All 5 about a picked heading gives 3 answers and 2 "not asked: $1.00 cap reached", cards side by side; no page errors |
| Real: ask the architect about spec-001 §3a | installed Claude Code 2.1.295, `--agent architect`, this repo, cap $0.60: 17 s, read `specs/001-desk-core/spec.md` only (Grep, Read), verdict **Concerns** with 3 likes, 3 concerns each with a fix (parsed), 3 questions; about $0.10 (estimate from token counts) |

**Open:** the owner's own try on the desk. One real sample only: a persona answer cost about $0.10; a persona that reads many files will cost more, so "Ask all" may stop before the fifth persona at $1.00. Revisit the cap after a week of use (as the 2026-11-28 decision says).

## 2026-11-28 — Open questions settled for a trial

Owner: "let's try and we'll see how it goes". The three [NEEDS CLARIFICATION] items became provisional decisions: feedback.md in git; personas read the whole repo, read-only; Ask all capped at $1.00 per click (Claude's proposal, not measured).

## 2026-11-28 — Drafted

**Status:** Draft (no code). Written from the owner's asks of 2026-11-28: personas as markdown files that can be
asked for an opinion, easy Like / Dislike / Question feedback, and a code review action using sim-bench's standard.
brief.html is not written yet.

### How it was verified

| Claim | Evidence |
|---|---|
| Spec lints | `prd_lint.lint(spec, root=D:/product-desk)`: 0 errors, 13 warnings (all "no modified file names Rn"); with the CLI's default root (sim-bench-117) 1 error: `docs/CODE_REVIEW_CHECKLIST.md` doesn't exist there, as expected |
| Review standard source exists | `D:/sim-bench/docs/guides/CODE_REVIEW_CHECKLIST.md`, `D:/sim-bench/.claude/commands/code-review.md` (read 2026-11-28) |
