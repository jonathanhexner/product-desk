# spec-001 — Progress & verification updates

Newest first.

## 2026-12-18 — W7 close-out: sim-bench with only its desk.yaml (2.4, R15), code review (2.5), Implemented

**Status:** Implemented, with one owner-only item open: a real Telegram tap for R9. Branch `closeout/w7` (not merged).

**How the second project was checked.** sim-bench itself was not touched (nothing written or committed there). A
throwaway project folder (outside both repos) held copies of sim-bench's `.desk/desk.yaml`, `ROADMAP.md`, `TODO.md`,
`CLAUDE.md`, `docs/project/SIGHTINGS.md`, the review checklist and `/code-review` command, and three spec folders.
The real desk (worktree code, throwaway prefs, the installed Claude Code CLI) was started on it and driven with
Playwright. Nothing from sim-bench was copied into this repo.

**Code review (2.5):** [REVIEW.md](REVIEW.md), a self-review against `docs/CODE_REVIEW_CHECKLIST.md`. One High:
the Telegram bot token reached the console log (httpx logs request URLs at INFO). Fixed, with a test. Five Medium
(two fixed: `extra="forbid"` on page inputs, `app.py` split into `routes/`), six Low (three fixed). Open items are
in TODO.md. No High remains, so the status is Implemented (owner's rule for this close-out). R9 stays ◐ until the
owner taps one approval on the phone; the Stage 1 week of real use is still owed.

### How it was verified

| Claim | Evidence |
|---|---|
| R15 navigator from sim-bench's desk.yaml alone | real: 4 sections (Roadmap 16, Sightings 143, TODO 122, Specs 3), no page errors; the three old-format specs carry the "⚠ format" badge (they predate the eight-section PRD) |
| R15 a document opens | real: a sim-bench spec served as HTML, 7 `##` sections, feedback buttons and the Ask picker added on the way out |
| R15 chat | real: "what is the first rule in CLAUDE.md?" answered from that project's CLAUDE.md, ~$0.15 |
| R4 switcher badge, real | real: a Write waiting in a second scratch project showed as "scratch2 - 1 waiting" while the other project was open (after a page reload, see REVIEW L2); denied, file not created, ~$0.16 |
| R15 no project names in the package | `tests/test_generic.py::test_no_project_names_in_package` (now also `.md` / `.yaml`, and trip-notebook) |
| H1 token not logged | `tests/test_telegram.py::test_token_never_in_logs` (fails with the fix removed) |
| M1 page inputs refuse unknown fields | `routes/projects.py` `AddProject`, `actions.py` `RunAction` (`extra="forbid"`); full suite |
| M2 routes split, behaviour unchanged | `product_desk/routes/` (guard, hub, projects, documents, chat); `app.py` 472 → 134 lines; every existing test unchanged and green |
| Full suite | `PYTHONPATH=D:/pd-wt/closeout .venv/Scripts/python -m pytest -q` → 284 passed (39 in Chromium), 2026-12-18 |
| Real spend for all W7 / 3.5 / spec-003 checks | about $1.25 (estimates from the turn summaries) |
| Not done | the owner's Telegram tap (R9); the week of real use (Stage 1 gate); Part 4 persona views on REVIEW.md |

## 2026-12-18 — W5 Actions built (feature 2.2)

Stage 2 greenlit by the owner on 2026-12-18. Action buttons sit above the chat box, one per `actions:` entry in the project's `.desk/desk.yaml`. A click sends the prompt as a turn in the project's chat. An action whose prompt has `{input}` first opens a small box for the text. An action with `needs_approval: true` first shows what Claude will get, with **Yes, send** / **Cancel**. The server refuses an unconfirmed `needs_approval` action (409), so the check doesn't rely only on the page. With no `actions:` key the desk uses the owner's default list (decision 2026-12-18): Draft spec (`/prd {input}`), Code review (`/code-review`), Push branch (needs approval). `actions: []` means no buttons. The git-always-asks guard (1.8) is unchanged, so Push branch asks twice: once on the page and once more when Claude runs `git push`.

New: `product_desk/actions.py` (`ActionRunner`, `actions_router`), `static/actions.js`, `static/actions.css`. Small additions to shared files: two lines in `app.py` (import, `include_router`), three in `index.html` (stylesheet, `#actions` box, script). `desk.js` unchanged. `config.py` gets `default_actions`. Both routes re-read desk.yaml (as `/api/nav` does), and a click carries the action's label, so a list that changed in the meantime gets "reload the page" instead of running the wrong action.

## 2026-12-18 — W4 built: session list per project, continue a session after a restart (R12)

Owner greenlit Stage 2 on 2026-12-18. Built on branch `stage2/w4-sessions` (not merged).

Built:
- `product_desk/transcripts.py` (`TranscriptStore`): an index only (id, title, started, updated) in `~/.product_desk/sessions/<project id>.json`, newest first, at most 200 per project. The title is the session's first prompt on one line (80 characters). A broken index file reads as empty. Transcripts stay with the SDK.
- `AgentSession`: records its session id and title through `on_session` when the SDK's `init` arrives; `resume(session_id, title)` closes the agent process so the next prompt starts one with `resume=<id>`; `resume(None)` starts a new conversation. Refused while a turn runs.
- `product_desk/sessions_api.py`: `GET /api/sessions?project=`, `POST /api/projects/{pid}/sessions/{sid}/resume`, `POST /api/projects/{pid}/sessions/new`. Only ids in the project's index reach the agent (404 otherwise; ids are also checked to be plain UUID-like text). `indexed()` wraps the session factory so every session records itself.
- Opening a session shows where it left off: the last 40 user / Claude texts, read with the SDK's `get_session_messages` (tool calls left out). If the transcript can't be read, the session still continues and the page says so.
- Page: a "Session" picker above the chat (`static/sessions.js`), disabled while a turn runs.

Choices made in W4, not in the spec text:
- Routes live in a new module, not in `app.py` (3 lines there: import, store, `include_router`). `desk.js` now re-sends every socket message as a `desk:event` DOM event so add-ons need no hooks inside it, and handles the new `session_switched` event (clear the chat, show the look-back and a note).
- The index lists only sessions started on the desk, not every terminal session in the project folder (the SDK's `list_sessions` would show those too).
- Resuming a session keeps its id (checked for real: the SDK returned the same id after `resume`).

## 2026-12-18 — W6 built: layouts and roles (feature 2.3)

Owner greenlit Stage 2 (2026-12-18) and decided **no role hides the chat**: it is an open / close panel in every layout and role, its state remembered. The spec text, brief and roadmap now say so.

Built (on branch `stage2/w6-layouts`):
- `product_desk/prefs.py`: `Prefs.role`, `Prefs.pinned` (project id -> paths); `PrefsUpdate`, the only thing the page may change (layout, role, pinned; `permission_mode`, channel and the rest are refused with 422); `page_prefs` (never sends the channel token).
- `product_desk/layout.py`: a `brief.html` is served with its role's anchor set (`location.hash`) before its own scripts run, unless the link already names one. Works from the navigator, a pinned item or a link inside another document. Anchors from `desk.yaml` that aren't plain names are ignored.
- `product_desk/app.py`: `GET` / `PUT /api/prefs`, `GET /api/projects/{pid}/roles`; the role anchor in `raw_document`.
- `product_desk/static/layout.js` + `layout.css` (new): Role picker, Navigator and Chat buttons in the header; splitters for the navigator and chat widths (drag, arrow keys, double-click resets; desktop only); Pin / Unpin on the document bar and a Pinned section on top of the navigator. With the chat closed, waiting approvals show as "N waiting" on its button; picking a target in Ask mode opens it.
- `desk.js` / `index.html`: four one-line hooks and two tags only (other packages edit these files in parallel).

Choices made here, not in the spec text:
- The document pane can't be hidden (it is the desk's centre); the navigator and chat can.
- The anchor is applied server-side, so changing role re-opens the open document instead of a fragment jump (the brief reads its hash only at load).
- `desk.css` was not created; W6 styles live in `layout.css`.

### How it was verified

| Claim | Evidence |
|---|---|
| `{input}` is filled, empty text refused, other braces kept | `tests/test_actions.py::test_input_is_substituted` |
| `needs_approval` sends nothing until confirmed | `tests/test_actions.py::test_needs_approval_asks_first` |
| Changed list refused, not misrun | `tests/test_actions.py::test_changed_action_list_is_refused` |
| Default list when desk.yaml has none; `actions: []` means none | `tests/test_actions.py::test_default_actions_when_desk_yaml_has_none` |
| Route sends a real chat turn (fake agent), 409 without confirm | `tests/test_actions.py::test_action_route_sends_a_chat_turn` |
| Busy session 409, unknown project 404, foreign origin 403, bad desk.yaml 422 naming the key | `tests/test_actions.py::test_action_route_refuses_busy_and_foreign` |
| Buttons, text box, confirm / cancel in a real browser, no page errors | `tests/e2e/test_actions_e2e.py::test_action_buttons_send_turns` (screenshots looked at) |
| git push still always asks | `tests/test_permissions.py::test_git_push_asks_even_if_allowed` (unchanged) |
| Full suite | `pytest -q` → 190 passed (2026-12-18) |

Not done: the button list doesn't refresh live when desk.yaml changes. It refreshes on page load or project switch.

| R12 index: newest first, first title kept, projects apart, broken file, odd ids refused, bounded | `tests/test_transcripts.py::test_store_roundtrip_newest_first`, `::test_store_broken_file_reads_empty`, `::test_store_refuses_odd_ids`, `::test_store_keeps_a_bounded_list`, `::test_title_is_one_short_line` |
| R12 look-back is text only | `tests/test_transcripts.py::test_past_messages_keep_text_only`; real: `past_messages(sdk_messages(...))` on two real product-desk transcripts gave user / Claude texts |
| R12 restart, list, open, continue through `resume` | `tests/test_transcripts.py::test_resume_after_restart` (new registry + app on the same prefs; next client has `options.resume == "s-day1"`; a reloaded page sees the switch) |
| R12 refusals: unknown or other project's id 404, busy 409, unreadable transcript still continues, new conversation | `tests/test_transcripts.py::test_new_conversation_and_refusals`, `::test_list_unknown_project`, `::test_session_records_first_prompt_and_resumes` |
| R12 in a browser | Playwright `tests/e2e/test_sessions_e2e.py::test_continue_a_saved_session` (pick, look-back shown, prompt continues with `resume`, back to New conversation, no page errors); screenshot looked at |
| R12 real | real (2026-12-18, installed CLI): turn 1 "remember PELICAN-42", session closed, new `AgentSession` resumed from the index; turn 2 answered "PELICAN-42"; same session id; ~$0.52 |
| Full suite | `pytest -q` → 193 passed (10 in Chromium) |
| Not done | the owner's own try in the running desk |

| R14 prefs: layout, role, pinned saved and merged | `tests/test_prefs.py::test_prefs_roundtrip_layout_role_pinned`, `::test_update_keeps_what_it_leaves_out`, `::test_old_prefs_file_without_role_still_loads` |
| The page can't change other prefs (e.g. `bypassPermissions`) | `tests/test_prefs.py::test_update_refuses_other_keys_and_bad_values`; `tests/test_layout.py::test_put_prefs_cannot_change_other_prefs`, `::test_put_prefs_refused_from_foreign_origin` |
| R14 roles: anchor only in briefs, Ask picker kept | `tests/test_layout.py::test_brief_served_with_role_anchor_only_for_briefs`, `::test_role_anchor`, `::test_inject_runs_before_the_page_scripts`, `::test_roles_route_reads_desk_yaml` |
| R14 in a browser: role opens the brief's tab, switch re-opens, remembered | `tests/e2e/test_layout_e2e.py::test_role_opens_brief_layer` |
| Chat open / close in every role, remembered, waiting approvals counted | `tests/e2e/test_layout_e2e.py::test_chat_panel_opens_and_closes_and_is_remembered` |
| Navigator hide, chat width by drag, kept after reload | `tests/e2e/test_layout_e2e.py::test_hide_navigator_and_resize_chat` |
| Pinned documents | `tests/e2e/test_layout_e2e.py::test_pin_button_adds_and_removes` |
| Phone width still has no side scroll | `tests/e2e/test_layout_e2e.py::test_phone_width_layout_controls_fit`; `tests/e2e/test_desk_e2e.py::test_phone_width_has_no_side_scroll` |
| Screenshots looked at | `DESK_E2E_SHOTS` run: role "arch" shows the Architecture layer; chat closed shows "Chat 1 waiting" with the document full width |
| Full suite | `.venv/Scripts/python -m pytest -q` -> 203 passed (23 in Chromium) |
| Not done | real: the owner's own try on sim-bench / trip-notebook briefs |

## 2026-11-28 — W3 committed; the page checked in a real browser

Owner: "commit W3 and install playwright to check the page". W3 committed as `fec4e96`. Installed `playwright==1.65.2` (dev dependency) and Chromium. Added `tests/e2e/test_desk_e2e.py`: 9 tests that drive the page in Chromium against a real uvicorn server, using the sample project and the fake agent (no real turns). I looked at the screenshots, and at one of your running desk with a sim-bench spec.

Found and fixed in the browser:
- **The "Live updates refused" message never showed.** A socket refused before it was opened reaches the browser as a bare 1006, so the page kept retrying silently. For a missing token only, the guard now opens the socket and closes it at once with 4403, sending nothing. Foreign origins are still refused before opening (`tests/test_server.py::test_real_server_refuses_foreign_origin_socket_before_accept`).
- **With sim-bench's 161 navigator items, the whole page grew to the navigator's height.** The document frame stretched to thousands of pixels. Now the navigator scrolls on its own and the document and chat fit the window.
- **Wide markdown tables overflowed the document frame;** they now scroll inside it.
- **Question cards:** the radio buttons sat above their labels, and the "pick an option" note stayed after answering.
- **On a phone-width screen** the navigator kept a 340 px column and a stray border.

### How it was verified

| Claim | Evidence |
|---|---|
| Navigator and document in a browser | `tests/e2e/test_desk_e2e.py::test_navigator_and_document` (no page errors) |
| R6 open document and navigator refresh within 3 s, flagged | `tests/e2e/test_desk_e2e.py::test_doc_refreshes_after_edit` |
| R8 / R9 chat stream, approval card, Approve, summary | `::test_chat_stream_and_approval`, `::test_question_card` |
| R10 Stop in the page | `::test_stop_button` |
| R5 render OK prompt in the page | `::test_render_needs_ok_on_page` |
| Phone width, long navigator, missing token | `::test_phone_width_has_no_side_scroll`, `::test_long_navigator_scrolls_on_its_own`, `::test_page_without_token_says_so` |
| Real content | real: running desk, sim-bench spec 115 as markdown: 2 mermaid diagrams drawn, 3 tables, no page errors |
| Full suite | `.venv/Scripts/python -m pytest -q` → 120 passed (9 in Chromium) |
| Still not done | Telegram real check (needs a bot token and chat id in prefs) |

## 2026-11-28 — W3 built: chat, approvals (page + Telegram), stop

Owner: "commit the docs and start W3". The sign-in docs were committed as `79e5e14`.

Built:
- `product_desk/agent_session.py` (`AgentSession`): one SDK client per project; streamed text, tool rows, turn summary; Stop with drain; Retry continues the same conversation; API-key variables removed from the agent's environment.
- `product_desk/permissions.py` (`PermissionBroker`): page and phone answers, first one wins; 10-min deny; questions, plans; git guard; `bypassPermissions` refused.
- `product_desk/channels/{base,__init__,telegram}.py`: the `MessageChannel` interface, `pump`, `make_channel` and `TelegramChannel` (outbound long-poll, buttons, `/ask` `/status` `/stop`).
- Chat over the project WebSocket in `app.py`. A reloaded page gets the current turn and any waiting approvals back.
- `static/desk.js`: the page script moved out of `index.html`, plus the chat pane.
- `httpx` moved from dev to runtime dependencies (Telegram).

Found on the real runs:
- The SDK's `total_cost_usd` is a running total for the session, not the turn's cost. A one-word reply showed $0.19. The desk now shows the difference per turn (labelled "this turn (estimate)") and keeps the session total.
- My check script's first run was fooled by the replay of an earlier turn on reconnect. The script now skips the replay; the desk was right.

Choices made in W3, not in the spec text:
- Edits and Bash calls feed the file watcher through `PreToolUse` / `PostToolUse` hooks, so the agent's own edits aren't flagged and changes during a Bash call show as "changed during the turn" (completes R6's W3 part).
- Paths on cards and tool rows are relative to the project.
- When a turn comes from the phone (`/ask`), its end is sent to the phone.
- A question with one single-choice question gets option buttons on the phone; others say "answer on the desk".
- `desk.css` was not split out; the styles stay in `index.html` (small; one file fewer).

### How it was verified

| Claim | Evidence |
|---|---|
| R7 options: cwd, user + project + local settings, partial messages, resume, hooks | `tests/test_agent_session.py::test_options_use_project` |
| R7 real | real: the same question ("first instruction in CLAUDE.md?") in sim-bench and product-desk: each read its own CLAUDE.md and gave a different answer |
| R8 stream, tool rows, cost and context estimate | `tests/test_agent_session.py::test_events_from_fake_client`, `::test_turn_summary_has_cost`, `::test_turn_cost_is_the_difference_of_session_totals`, `::test_paths_shown_relative_to_project`; `tests/test_chat_app.py::test_prompt_streams_and_approval_from_page` |
| R8 real | real: two one-word turns: $0.10, then $0.13 (session total $0.23); context ~3% |
| R9 page approvals, first answer wins, 10-min deny, questions, plans | `tests/test_permissions.py` (`::test_timeout_denies`, `::test_first_answer_wins`, `::test_question_shows_options`, `::test_question_answered_by_option_number`, `::test_plan_approval`, `::test_deny_all_on_stop`, `::test_card_shows_target_not_contents`); `tests/test_chat_app.py::test_second_answer_reports_answered`, `::test_reconnect_replays_turn_and_waiting_approval` |
| R9 phone | `tests/test_channels.py` (fake channel, first answer wins, commands, bad reply); `tests/test_telegram.py` (fake Bot API: `::test_other_chat_ignored`, buttons, commands, questions, poll retry); `tests/test_chat_app.py::test_ask_from_phone_approves_on_phone` |
| R9 real (page) | real: scratch git project: Edit card for `notes.md` approved on the page, file changed; `approval_done` received |
| R9 real (phone) | **not done**: needs a Telegram bot token and chat id in prefs |
| R10 stop, drain | `tests/test_agent_session.py::test_interrupt_drains_old_output`, `::test_send_while_running_is_refused` |
| R10 real | real: Stop 2.2 s into a 600-word answer; 0 text events after Stop; next prompt answered "pineapple" with nothing from the stopped turn |
| R11 plain failures, Retry, subscription login | `tests/test_agent_session.py::test_agent_start_failure_is_plain`, `::test_process_death_mid_turn_then_retry_resumes`, `::test_api_key_removed_from_env`, `::test_other_credential_source_warns`; `tests/test_chat_app.py::test_agent_start_failure_message` |
| R11 real | real: every session's `init` reported `apiKeySource` = `none` (subscription), with `ANTHROPIC_API_KEY` set in the shell that started the desk |
| R13 git guard (◐: actions are W5) | `tests/test_permissions.py::test_git_push_asks_even_if_allowed` (8 commands) |
| R13 real | real: scratch project whose `.claude/settings.json` allows `git add` and `git commit`: the commit still asked ("git commit changes history or a remote; the desk always asks"), denied, `git log` still shows only `init` |
| Full suite | `.venv/Scripts/python -m pytest -q` → 110 passed |
| Not done | Telegram real check; clicking the chat pane in a browser (I drove the desk through its socket, not a browser; `desk.js` syntax-checked with node) |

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
