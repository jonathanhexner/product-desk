# spec-002 — Progress & verification updates

Newest first.

## 2026-12-18 — 3.5: personas, feedback and code review on sim-bench with only its desk.yaml

**Status:** In Progress. R15 ● and R9 ● (first real `/code-review` run). Checked on a throwaway copy of part of
sim-bench (its desk.yaml, roadmap, TODO, CLAUDE.md, sightings, review checklist, `/code-review` command and three spec
folders), with the real desk and the installed CLI, driven by Playwright. sim-bench itself was only read.

**Which `/code-review` runs:** the project's own `.claude/commands/code-review.md`, not Claude Code's built-in
code-review skill. The session transcript shows `<command-name>/code-review</command-name>` expanded to that file's
text ("Apply `docs/guides/CODE_REVIEW_CHECKLIST.md` ..."), and the agent then read that checklist.

**Found and fixed:** sim-bench's REVIEW.md files use an older layout (one `### §N <area> — <verdict>` heading per
checklist section, findings tagged inline as `**F2 (high)**`). The desk read them as **0 findings, no open High**, so
Mark Implemented was enabled although the fresh review had 4 High findings and 4 `fail` sections. `review.py` now
reads inline severity tags anywhere in a line, and a `fail` section with no High finding of its own counts as a High
finding named after the section (`§7`). Decisions are written back as `[Status: ...]` after the tag or heading.
After the fix the panel showed "12 findings, 6 open High" and Mark Implemented was disabled, naming them.

### How it was verified

| Claim | Evidence |
|---|---|
| R15 persona from a picked element | real: Ask mode on, a heading of a sim-bench spec picked, Architect asked: verdict Concerns with likes, concerns + fixes and questions on the card; ~$0.22 of the $1.00 cap |
| R15 feedback saves | real: Like with a note and a Question saved to `feedback.md` in the copied spec folder (anchors `#1-problem`, `#2-goal`); "Feedback (2)" listed |
| R9 real `/code-review` | real: Run code review on a copied spec: the agent ran git / ls (allowed by the owner's rules), read the checklist and the spec files, wrote REVIEW.md (approved on the page), added TODO lines (approved), an updates.md edit denied; ~$0.55 |
| R9 which command ran | the session transcript: the project's `.claude/commands/code-review.md` was expanded (see above) |
| R10 / R12 per-section reviews read and gated | `tests/test_review.py::test_parse_sectioned_review_with_inline_tags`, `::test_sectioned_decisions_written_back` (made-up fixture); real: panel "12 findings, 6 open High", Mark Implemented disabled; the existing sim-bench reviews parse (5, 6 and 11 findings; two all-pass reviews have none) |
| R13 on old specs | real: the three copied specs show "⚠ format" (they predate the eight-section PRD) |
| No page errors | Playwright `pageerror` list empty in every run |
| Full suite | 284 passed (39 in Chromium), 2026-12-18 |
| Not done | R5 buttons on review findings, R7 question → persona and the open-questions reader, R10 Part 4 persona views, R11 Ask persona on a finding, this spec's own `/code-review` |

## 2026-12-18 — W1 personas built (feature 3.1, Ask a persona)

**Status:** In Progress. T1.1-T1.4 done on branch `spec002/personas` (not merged). R1-R4 ●.

What the owner gets: under the chat box, a persona picker (CEO, Eng lead, Architect, App designer, Product designer, "All 5 (cap $1.00)") and an **Ask persona** button. It asks about the section picked in Ask mode, or else the whole open document; text in the chat box is the question (optional). Answers show in the chat as cards side by side (sideways scroll in a narrow chat): verdict chip (Like / Concerns / Block), why, likes, concerns with their fixes, questions, cost, and the full answer folded.

How it works:
- Each persona turn is its own short Claude Code process, run as the persona's subagent (`--agent <name>`, its file passed as the agent definition), not a turn in the project's chat. So it doesn't block or clutter the chat session.
- Read-only by three locks: only Read / Grep / Glob exist in the turn (`tools`), write and command tools are disallowed, and `ReadOnlyGuard` (permissions.py) denies anything else both as `can_use_tool` and as a PreToolUse hook on every tool (a settings allow-rule can skip `can_use_tool`, not the hook). Permission mode is always `default` for personas, whatever the owner's pref.
- Cap: one click (one persona or all five) has $1.00. "Ask all" asks one persona after another; each gets what is left as `max_budget_usd`; under $0.02 left, the rest are listed "not asked: $1.00 cap reached". Stop on the run cancels it.
- Files: project `.claude/agents/<agent>.md` first, else the desk's default in `product_desk/personas/` (copies of this repo's five, with product-desk-only lines made generic). `desk.yaml` `personas:` maps role to `{agent, anchor}`; the default is the five roles.

Differences from the spec sketch: routes are `/api/personas/ask`, `/api/personas/ask_all`, `/api/personas/stop` (not `/api/ask`); `PersonaService.ask` takes a `Persona` and returns a parsed `PersonaAnswer`; "Ask all" runs one after another, not in parallel, so the cap can stop it.

## 2026-12-18 — Feature 3.2: Like / Dislike / Question on every section

**Branch:** `spec002/feedback` (not merged). Under each `##` / `###` heading and each `[data-feedback]` region of a
document in the pane there are three small buttons. A click only tells the desk page which section; the page shows
"Like on 2. Requirements" with an optional note box, and Save writes one entry to `feedback.md` next to the document
(the `.md` source is named when the shown file is a rendered `.html`). Under the document bar, "Feedback (n)" lists
this document's entries with Remove; each button shows its count ("Like 1"). Edit turns from Ask mode name
`feedback.md` and ask the agent to mark entries it acted on `Status: done - <what changed>`.

- **How:** `product_desk/feedback.py` (store + routes), `static/feedback_bridge.js` (buttons in the frame, added on the
  way out next to the Ask picker; markdown pages get it from desk.js), `static/feedback.js` + `feedback.css` (note box,
  list, Remove). Shared files: `app.py` +4 lines, `desk.js` +4, `index.html` +2.
- **Format:** `### fb-xxxxxxxx | YYYY-MM-DD HH:MM | like | specs/NNN-x/spec.md#anchor`, then `Section:`, the note as
  `> ` lines (so a note can't start a new entry), `Answer:`, `Status:`. UTF-8, LF. Lines the agent adds survive a Remove.
- **Decision (mine, for the owner to confirm):** R6 says append-only; the owner can still remove an entry (asked for in
  feature 3.2). New entries always go at the end; git keeps removed ones.
- **Security:** only the desk page writes. The frame is sandboxed (opaque origin), so a document's own script can't
  call `/api/feedback` (the Origin guard refuses `null`), and its forged "pick" only opens the note box when it comes
  from the shown frame, never saves.
- **Not done here:** buttons on review findings (3.3's table), sending a Question to a persona (3.1), the navigator's
  open-questions reader (R7).

## 2026-12-18 — W3 built: code review on the desk (3.3) and the PRD format check (3.4)

**Status:** built on branch `spec002/review`, not merged. Requirements R9-R14 have code and tests; R10's Part 4
persona views are not read into the table yet, and "Ask persona" on a finding waits for 3.1 (personas).

- **Review panel:** when the open document sits in a spec folder (one with a `spec.md`), a panel under the
  document bar shows the REVIEW.md findings (id, severity, finding, evidence, status) with Accept / Waive / Fix,
  plus Run code review, Open REVIEW.md and Mark Implemented. Run sends `/code-review specs/NNN-x` as a chat turn
  and opens REVIEW.md when the turn ends. Fix sends a turn naming the finding; Waive asks for a reason. Each
  decision is written into the finding's Status column (a column is added if the table has none).
- **Gate:** Mark Implemented is refused (HTTP 409, button disabled with the reason) while a High finding is
  neither fixed nor waived, or when there is no REVIEW.md. "Accepted" means agreed, not closed. Only the Status
  value in spec.md changes.
- **PRD check:** `spec_glob` items carry a `warning` naming missing sections; the navigator shows a "⚠ format" badge
  with the list as its tooltip. This repo's three specs pass; the sample project's fixture specs are flagged.
- **Standard:** checklist §1-§8 match sim-bench's (§9 security and Part 4 persona views are ours). The
  `/code-review` command now asks for `| # | Finding | Evidence | Status |` tables under High / Medium / Low.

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
| Entries appended, newest last, readable back | `tests/test_feedback.py::test_entry_appended`, `::test_format_roundtrip` (non-ASCII note, `|` in heading, quoted `###`) |
| Note optional, capped at 500 characters | `tests/test_feedback.py::test_note_is_optional_and_capped` |
| Remove drops only that entry; agent edits kept | `tests/test_feedback.py::test_remove_keeps_everything_else` |
| Answer under a question; open questions listed | `tests/test_feedback.py::test_answer_appended` |
| Edit turn names feedback.md; Ask turn doesn't | `tests/test_feedback.py::test_revise_prompt_includes_feedback` (real WebSocket, fake agent) |
| Routes: add / list per document / remove; bad kind, path, project, extra field, `Origin: null` refused | `tests/test_feedback.py::test_routes_add_list_remove`, `::test_routes_refuse_bad_input` |
| Buttons on each `##`/`###` and `[data-feedback]`; heading text and file on disk unchanged | Playwright `tests/e2e/test_feedback_e2e.py::test_buttons_on_each_section`, `tests/test_feedback.py::test_feedback_buttons_injected_into_html` |
| Like + note saved, count shown, Remove clears file and count | Playwright `tests/e2e/test_feedback_e2e.py::test_like_with_note_saved_and_removed` |
| Cancel writes nothing; Save with no note works | Playwright `::test_question_without_note_and_cancel` |
| Forged pick from another window ignored | Playwright `::test_forged_pick_from_page_ignored` |
| Markdown documents get the buttons too | Playwright `::test_markdown_document_has_buttons` |
| Full suite | 236 passed (was 222 on main) |
| Findings parsed from a real REVIEW.md | `tests/test_review.py::test_parse_findings_table` (made-up fixture shaped like a real REVIEW.md): 11 findings, H1 H2 open; `::test_parse_bullet_findings_from_this_repo` (spec-003 REVIEW.md, bullets L1-L6) |
| Waive needs a reason; decisions written back | `tests/test_review.py::test_waive_needs_reason`, `::test_decision_written_back` |
| Open High blocks Implemented | `tests/test_review.py::test_high_blocks_implemented`, `::test_review_routes_decide_and_gate` (409 naming H1, spec.md unchanged; passes after the waiver) |
| Run sends the project's `/code-review` | `tests/test_review.py::test_action_runs_project_command` (refused with a plain message when `.claude/commands/code-review.md` is missing) |
| Fix on a busy agent changes nothing | `tests/test_review.py::test_fix_on_busy_agent_leaves_review_unchanged` |
| Paths, unknown fields, foreign origin refused | `tests/test_review.py::test_review_refuses_bad_spec_paths_and_missing_review` |
| Missing PRD section flagged in the navigator | `tests/test_prd_check.py::test_missing_architecture_flagged`, `::test_spec_glob_reader_carries_warning`, `::test_this_repos_specs_pass` |
| Review standard present | `tests/test_repo_docs.py::test_review_standard_present`, `::test_command_asks_for_the_table_the_desk_reads` |
| Works in a real browser | `tests/e2e/test_review_e2e.py::test_findings_decisions_and_gate` (Chromium, fake agent: badge, panel, Waive with reason, Fix turn, gate, Mark Implemented, Run then REVIEW.md opens); `::test_no_panel_outside_spec_folders` |
| Nothing else broke | full suite: 243 passed (was 222), `PYTHONPATH=<worktree> .venv/Scripts/python -m pytest -q`, 2026-12-18 |
| Real agent | not run (no paid run in this package); to do with 3.5 on sim-bench |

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
