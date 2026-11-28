# spec-001 — Progress & verification updates

Newest first.

## 2026-11-28 — W2 committed; sign-in decided (subscription login)

Owner: "commit W2, use my subscription login". W2 committed as `57b6a27` on `spec/001-w1`. The sign-in question is resolved (Decisions); T3.1 done.

Found: this PC's shell sets `ANTHROPIC_API_KEY`, and the agent uses it ahead of the subscription login, so desk turns would have been billed to the API key. The desk therefore removes it from the agent's environment.

### How it was verified

| Claim | Evidence |
|---|---|
| With the key in the environment the SDK uses it | real: one-turn `query()` with `ANTHROPIC_API_KEY` set: `init.apiKeySource` = `ANTHROPIC_API_KEY`, reported cost $0.11 (billed to the API key) |
| With the key removed it uses the subscription login | real: same turn after `os.environ.pop("ANTHROPIC_API_KEY")` in that process: `apiKeySource` = `none`, result `ok`, no error |
| Test for the env removal | to be written in W3: `tests/test_agent_session.py::test_api_key_removed_from_env` |

## 2026-11-28 — W2 done (document pane, file watcher)

Owner: "yes" (commit W1, start W2). W1 committed as `e4b3210` on branch `spec/001-w1`.

Built: `product_desk/documents.py` (`DocumentService`), `product_desk/watcher.py` (`FileWatcher`, `Change`), routes `GET /api/doc`, `POST /api/projects/{pid}/render-ok`, `GET /doc/{pid}/{path}` and a live project WebSocket in `app.py`; document pane and live refresh in `static/index.html`; tests `tests/test_documents.py`, `tests/test_watcher.py`, `tests/test_server.py`, `tests/helpers/fake_render.py`.

Found on the real server: every WebSocket got HTTP 404, in W1 too. uvicorn needs the `websockets` package to accept a socket upgrade, and the test client never does an upgrade, so the W1 tests passed without it. Fixed by pinning `websockets==16.0`; `tests/test_server.py` now runs a real uvicorn server so this can't come back unnoticed.

Choices made in W2, not in the spec text:
- Project documents load in a sandboxed frame (`sandbox allow-scripts allow-popups`, sent as a CSP header too). A spec page's own scripts (mermaid) run, but they can't reach the desk's API, its page or the launch token.
- The render OK is stored as folder + command, so a changed `render` line in desk.yaml asks again.
- The watcher polls only desk.yaml, the navigator's files and globs, and the open document. A full walk of sim-bench takes about 6 s; this set (114 files) takes 18 ms.
- Files under dot folders (`.git`, `.venv`) aren't served; `.desk/` is.
- In-browser markdown uses marked 12.0.2 and mermaid 10.9.1 from jsdelivr, so markdown without a render command needs internet.
- R6 is ◐: the 3 s refresh is tested, and the Playwright browser test is W6. Wiring of `mark_own` / `bash_started` to the agent's tools is W3.

### How it was verified

| Claim | Evidence |
|---|---|
| R5 stale .md rendered; fresh not re-rendered; no command = markdown; first use needs OK; failure plain; no shell | `tests/test_documents.py::test_stale_markdown_uses_render_command`, `::test_fresh_html_is_not_rendered_again`, `::test_markdown_without_render_command`, `::test_render_needs_first_use_ok`, `::test_render_failure_is_plain`, `::test_render_runs_without_shell`, `::test_split_command_appends_path_and_keeps_spaces` |
| R5 paths outside the project, in dot folders, missing: refused plainly | `tests/test_documents.py::test_refused_paths_are_plain`; `tests/test_app.py::test_raw_document_outside_project_refused` |
| R5 OK flow and sandbox over HTTP | `tests/test_app.py::test_render_ok_flow`, `::test_raw_document_is_sandboxed`, `::test_doc_route_returns_markdown` |
| R5 real | real: copy of sim-bench spec 115 with `render:` set to sim-bench's md2html: 409 before the OK; after the OK it rendered in 0.6 s; second open not re-rendered; served with the sandbox header, 34 KB with mermaid; foreign Origin 403. sim-bench itself (no desk.yaml): spec 115 returned as markdown, 17,507 chars |
| R6 change within 3 s; own vs outside vs during-turn; created / deleted under a glob | `tests/test_watcher.py::test_change_reported_within_3s`, `::test_own_edit_is_not_flagged`, `::test_bash_change_marked_during_turn`, `::test_created_and_deleted_under_glob`, `::test_watch_adds_open_document_quietly`, `::test_patterns_follow_desk_yaml` |
| R6 pushed over the socket | `tests/test_app.py::test_ws_pushes_file_change`; `tests/test_server.py::test_real_server_pushes_file_change`, `::test_real_server_refuses_socket_without_token` |
| R6 real | real: socket to the running desk: outside edit of spec.md reported after 0.33 s as `outside`; the desk's re-render of spec.html reported as `own`; socket without token refused with 403. sim-bench rescan 18 ms |
| Full suite | `.venv/Scripts/python -m pytest -q` → 65 passed |
| Not done | the page itself not tried in a browser by me (Playwright browsers not installed): clicking, the frame and the flag are untested by a browser; the JS was syntax-checked with node. No commit for W2 yet |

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
