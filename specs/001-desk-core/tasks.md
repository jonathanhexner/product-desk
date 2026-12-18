# spec-001 — Tasks

**Spec:** [spec.md](spec.html) · **Brief:** [brief.html](brief.html) · **Status:** Implemented 2026-12-18 (W1-W7 built; [REVIEW](REVIEW.md) 0 open High; open: the owner's Telegram tap for R9)

Rough size (estimate, not measured): thin version W1-W3 about 4 days; W4-W7 about 3-4 more. Each W merges on its own.

## Design notes
- **D1:** thin first. W1-W3 give a working desk (navigator, live documents, chat with approvals and stop) on a plain three-pane page. W4 starts only after the owner has used it for a week (Stage 1 gate).
- **D2:** helpers stay framework-free (no FastAPI imports outside `app.py`) so they test without a browser; `NavigatorIndex.build(project_root)` is the one entry the routes call.
- **D3:** tests use a small fake project in `tests/fixtures/sample_project/` and a fake `ClaudeSDKClient`; the real agent is used only in the "real:" checks.
- **D4:** `bypassPermissions` is rejected at config load and at session start, not just hidden in the page.
- **D5 (review 2026-11-28):** security first in W1: the `local_only` guard checks client address, `Host`, `Origin` and the per-launch WebSocket token before any other route exists. Git changes are forced to "ask" by a `PreToolUse` hook, because `can_use_tool` is skipped when a project's rules already allow a command.

## Stage 1 — thin desk

### W1 — Server, config, readers, project switcher (~1.5 days)
- [x] T1.1 `pyproject.toml` (package `product_desk`, pinned deps); create `.venv`; `pip install -e .` — R1
- [x] T1.2 `DeskConfig`, `NavSource`, `ActionSpec` in `product_desk/config.py`: schema, defaults, plain errors — R2
- [x] T1.3 `Prefs` in `product_desk/prefs.py` (`~/.product_desk/prefs.json`); `ProjectRegistry` in `product_desk/projects.py` — R4
- [x] T1.4 [P] Four readers in `product_desk/readers.py`; `NavigatorIndex` in `product_desk/navigator.py` — R3
- [x] T1.5 `create_app` in `product_desk/app.py` with the `local_only` guard (address, `Host`, `Origin`, per-launch WebSocket token); `product_desk/__main__.py`; `scripts/desk.bat` — R1
- [x] T1.6 Tests `tests/test_config.py`, `tests/test_readers.py`, `tests/test_projects.py`, `tests/test_app.py`; fixture `tests/fixtures/sample_project/` — R1-R4

**Checkpoint:** `.venv/Scripts/python -m pytest tests/ -k "config or readers or projects or app"` green; `scripts/desk.bat D:\sim-bench` shows the sim-bench navigator.

### W2 — Document pane and file watcher (~1 day)
- [x] T2.1 `DocumentService` in `product_desk/documents.py`: `.html` as is, `.md` via `render` command (no shell, OK'd once per project) or in-browser markdown + mermaid — R5
- [x] T2.2 `FileWatcher` in `product_desk/watcher.py`, pushed over the project WebSocket; own vs outside edits — R6; Bash-time changes marked "changed during the turn"
- [x] T2.3 First `product_desk/static/index.html` (switcher + three panes, plain) — R5 R6
- [x] T2.4 Tests `tests/test_documents.py`, `tests/test_watcher.py` — R5 R6

**Checkpoint:** edit a spec in an editor; the open document refreshes within 3 s.

### W3 — Chat, approvals, stop (~1.5 days)
- [x] T3.1 Install `claude-agent-sdk`; confirm sign-in works on this PC: subscription login, `ANTHROPIC_API_KEY` removed from the agent's environment (2026-11-28) — R7 R11
- [x] T3.2 `AgentSession` in `product_desk/agent_session.py`: `cwd` = project, `setting_sources` user + project + local, `include_partial_messages`, turn summary (cost, estimated context fill) — R7 R8
- [x] T3.3 `PermissionBroker` in `product_desk/permissions.py`: `can_use_tool` waits for the page, 10 min timeout denies, `bypassPermissions` refused — R9; `AskUserQuestion` options and `ExitPlanMode` plan shown and answered on the page
- [x] T3.4 Interrupt with drain; plain failure messages with Retry — R10 R11
- [x] T3.5 `product_desk/static/desk.js`: chat stream, tool rows, Approve / Deny card, Stop — R8 R9 R10
- [x] T3.6 Tests `tests/test_agent_session.py` (fake client), `tests/test_permissions.py`, failure cases in `tests/test_app.py` — R7-R11
- [x] T3.7 `MessageChannel`, `ApprovalRequest`, `ChannelReply`, `pump` in `product_desk/channels/base.py`; `make_channel` in `channels/__init__.py`; tests `tests/test_channels.py` (fake channel) — R9
- [x] T3.8 `TelegramChannel` in `product_desk/channels/telegram.py`: approval message with buttons, turn-done note, `/ask` `/status` `/stop`; token + chat id from prefs; tests `tests/test_telegram.py` (fake Bot API) — R9

- [x] T3.9 (added 2026-11-28, ahead of W6) Browser tests `tests/e2e/test_desk_e2e.py` with Playwright + Chromium against a real server and a fake agent — R5 R6 R8 R9 R10

**Checkpoint:** real: in sim-bench, ask a question about its CLAUDE.md, approve one file edit on the page and one from Telegram, stop one turn.

**Stage 1 gate:** owner uses the thin desk for a week; findings go in updates.md before W4.

## Stage 2 — full desk

### W4 — Sessions (~½ day)
- [x] T4.1 `TranscriptStore` in `product_desk/transcripts.py`: index only (id, title, date); continue through the SDK's `resume` — R12 (2026-12-18; routes in `product_desk/sessions_api.py`, page list in `static/sessions.js`)
- [x] T4.2 Tests `tests/test_transcripts.py` — R12 (2026-12-18; 10 tests, plus Playwright `tests/e2e/test_sessions_e2e.py`)

### W5 — Actions (~½ day)
- [x] T5.1 `ActionRunner` in `product_desk/actions.py`; action buttons in the page; `needs_approval` asks once before sending — R13 (2026-12-18: `actions_router` adds `GET /api/actions`, `POST /api/actions/{id}`; page in `static/actions.js` + `actions.css`; default list in `config.default_actions`)
- [x] T5.3 `PermissionBroker.git_guard` `PreToolUse` hook for git commit / push / merge / rebase / reset / tag / branch -d; confirm hook names and return shape in the SDK reference first — R13 (built in Stage 1 (1.8); kept unchanged)
- [x] T5.2 Tests `tests/test_actions.py` (7) and `tests/e2e/test_actions_e2e.py` (1, browser) — R13

### W6 — Layouts and roles (~1 day)
- [x] T6.1 Pane visibility and widths, default role, pinned items through `PUT /api/prefs` — R14 (2026-12-18; navigator show / hide; the chat is an open / close panel in every role, owner 2026-12-18)
- [x] T6.2 Role switch opens briefs at the `roles` anchors from `desk.yaml` — R14 (2026-12-18; `product_desk/layout.py` sets the anchor in the served brief)
- [x] T6.3 Tests `tests/test_prefs.py`, `tests/test_layout.py`; Playwright `tests/e2e/test_layout_e2e.py` (screenshots stay on disk, outside git) — R6 R14 (2026-12-18)

### W7 — Second project and close-out (~1 day)
- [x] T7.1 sim-bench's own `.desk/desk.yaml` (git-excluded there) is the second project's config; real check on a copy (2026-12-18). No `examples/sim-bench.desk.yaml`: this repo is public — R15
- [x] T7.2 `tests/test_generic.py::test_no_project_names_in_package` (2026-12-18: also `.md` / `.yaml`, and trip-notebook) — R15
- [x] T7.3 README, CLAUDE.md, ROADMAP updates; full suite on Windows; `/code-review` → REVIEW.md (self-review 2026-12-18: 1 High found and fixed) — R15
