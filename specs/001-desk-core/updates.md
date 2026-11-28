# spec-001 — Progress & verification updates

Newest first.

## 2026-11-28 — Approved; W1 done (server, config, readers, project switcher)

Owner: "approve spec-001, start W1". Status Draft → In Progress. The open questions don't block W1 (sign-in blocks W3, default actions W5, second project W7).

Built: `pyproject.toml` (pinned: claude-agent-sdk 0.2.189, fastapi 0.165.0, uvicorn 0.54.0, pyyaml 6.0.4, pydantic 2.14.4), `.venv` on Python 3.13, `product_desk/{config,prefs,readers,navigator,projects,app,__main__}.py`, `scripts/desk.bat`, a first `static/index.html` (switcher + navigator only, ahead of T2.3 so the W1 checkpoint can be seen), tests and `tests/fixtures/sample_project/`.

Found on real data: sim-bench writes its Status line three ways (`**Status:** X`, `**Status**: X`, `Status: **X**`); the first reader only knew one, so 97 of 113 specs had no status. Fixed and covered by `test_spec_glob_status_formats`; now 112 of 113 have one (the last has no Status line).

Choices made in W1, not in the spec text: the guard compares `Origin` with the request's own `Host`, so a page on another local port (for example a dev server on localhost:3000) is refused too; a broken navigator source shows its error in its own section instead of failing the page; config paths that leave the project folder are refused.

### How it was verified

| Claim | Evidence |
|---|---|
| R1 guard: other address, wrong Host, foreign Origin, other local port, WebSocket without token all refused; same origin allowed | `tests/test_app.py::test_rejects_non_local_client`, `::test_wrong_host_rejected`, `::test_foreign_origin_rejected`, `::test_other_local_port_origin_rejected`, `::test_ws_without_token_rejected`, `::test_ws_foreign_origin_rejected`, `::test_same_origin_allowed` |
| R1 real | real: `scripts/desk.bat --no-browser --port 8798` served `/` with 200; `python -m product_desk D:/sim-bench` on 8799 refused `Origin: https://evil.example` with 403 (log: "refused http /api/projects: foreign origin") |
| R2 bad key named, defaults when missing | `tests/test_config.py::test_bad_key_is_named`, `::test_bad_nested_key_is_named`, `::test_missing_config_uses_defaults`, `::test_bad_yaml_is_plain`; `tests/test_app.py::test_bad_desk_yaml_is_plain` |
| R3 four readers | `tests/test_readers.py` (md_table, checkboxes, md_headings with and without `open`, spec_glob, six Status formats, path outside project refused, broken source) |
| R3 real | real: sim-bench with no desk.yaml → Specs 113 items (Implemented 48, Draft 29, In Progress 24, Code Review 6, DRAFT 2, none 1), README 48 headings |
| R4 sessions apart, badge (◐: real sessions arrive in W3) | `tests/test_projects.py::test_switch_keeps_sessions_apart`, `::test_pending_badge_other_project` (fake session), `::test_projects_survive_restart`, `::test_folder_gone_after_add_is_plain` |
| No project names in the package | `tests/test_generic.py::test_no_project_names_in_package` (it caught a "D:\\sim-bench" placeholder in index.html during W1; fixed) |
| Full suite | `.venv/Scripts/python -m pytest -q` → 41 passed |
| Files table | `app.py` and `static/index.html` are marked ● because the linter requires ● once a new file exists; W2-W3 still add their routes and panes |
| Not done | browser render check of spec.html (Playwright browsers not installed); no commit (owner's call) |

## 2026-11-28 — Review fixes applied

Owner: "apply the review fixes and update the briefs". All findings from the 2026-11-28 review are in spec.md and tasks.md:

| Finding | Where it went |
|---|---|
| A (High) other web pages could drive the desk | R1: `Host` / `Origin` check + per-launch WebSocket token; sketch `local_only`; T1.5; D5 |
| B (High) git approval not enforceable via `can_use_tool` | R13: `PreToolUse` hook forces "ask"; sketch `git_guard`; T5.3; risk on text matching |
| C user settings not loaded | R7 and sketch: `setting_sources` user + project + local |
| D questions and plan approval | R9: `AskUserQuestion`, `ExitPlanMode`; T3.3 |
| E render command runs from repo config | R5: no shell, OK'd once per project; risk |
| F `needs_approval` unclear | R13: asks once before the prompt is sent |
| G context fill source | R8: estimate from usage tokens, labelled |
| H Bash edits not marked as own | R6: "changed during the turn" |
| I Playwright check before Playwright exists | R6: marked "added in W6" |
| J transcripts duplicated the SDK | R12 / `TranscriptStore`: index only, `resume` through the SDK |
| K approvals in another project unseen | R4: switcher badge |
| Accuracy | ✚ markers on routes and page; added routes; `build(project_root)`; `NavSource`, `ActionSpec`, `NavItem` and the four readers drawn; CLAUDE.md row renamed |

Not applied: listing test files in the New files table. sim-bench's WORKFLOW.md puts test files in tasks.md per task, which tasks.md already does.

### How it was verified

| Claim | Evidence |
|---|---|
| Spec lints against this repo | `prd_lint.lint(spec, root=D:/product-desk)`: see CHANGES_LOG entry of 2026-11-28 "review fixes" |
| Every finding has a home | table above, each row names the requirement or task |

## 2026-11-28 — Message channel interface, Telegram first

Owner: "add the interface and keep Telegram first". `TelegramNotifier` (`telegram_bot.py`) became `MessageChannel` (`channels/base.py`) + `TelegramChannel` (`channels/telegram.py`); R9, plan, architecture, class diagram, code sketch, files table, tasks T3.7-T3.8 and a decision updated. Lint: see CHANGES_LOG entry of the same day.

## 2026-11-28 — Review, UI mock, Telegram option

**Status:** Draft (no code). Owner asked for a review, a UI mock with a phone view, and the Telegram option.

- Review of spec-001 given in chat: 2 High findings (other web pages can reach the local WebSocket; R13's git
  approval can't be enforced through `can_use_tool` alone) and 9 smaller ones. Not yet applied; waiting for the owner.
- UI mock (private canvas, open for comments): https://claude.ai/artifact/UGoWStn6pFAZ2cpCgaFT9i with three
  artboards: the desk on the PC, the desk on a phone (option c, later), and Telegram alerts (option a).
- Added `## 3a. Architecture` (component flowchart) and `## 4a. Code sketches` (AgentSession options,
  PermissionBroker.ask, local-only guard), per the owner's new PRD rule (2026-11-28).
- Telegram added to R9 (approve / deny from the owner's Telegram chat), `TelegramNotifier` in
  `product_desk/telegram_bot.py`, task T3.7, two risks, and an owner decision line. The phone layout stays out of Stage 1.

### How it was verified

| Claim | Evidence |
|---|---|
| Spec still lints | `prd_lint.py`: 0 errors, 13 warnings (all "no modified file names R2-R14", same as before) |
| Mock published | Artifact publish results v1-v4 for the URL above (2026-11-28) |
| brief.html exists | written 2026-11-28 00:00, just after the review listing; not yet updated for Telegram |

Lint call used (sim-bench's tool; it checks file tables against `D:/sim-bench-117`, so the warnings about files are expected):
`D:/sim-bench/.venv/Scripts/python D:/sim-bench-117/scripts/prd_lint.py D:/product-desk/specs/001-desk-core/spec.md`
