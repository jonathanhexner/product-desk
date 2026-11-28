# Change Log

Every change, newest first: date, tag ([FEATURE]/[BUGFIX]/[REFACTOR]/[DOCS]/[TEST]/[CONFIG]/[PERF]), files, change, reason.

### 2026-11-28 [TEST] Browser tests with Playwright; page fixes they found
**Files**: `tests/e2e/test_desk_e2e.py`, `tests/test_server.py`, `tests/test_app.py`, `pyproject.toml`, `product_desk/app.py`, `product_desk/static/{index.html,desk.js}`, `CLAUDE.md`; docs: spec-001 spec/tasks/updates/brief, ROADMAP.
**Change**: 9 Chromium tests against a real server with a fake agent. Fixes found with them:
- a missing-token socket is closed with 4403 after opening, so the page can say why;
- panes fit the window and the navigator scrolls on its own;
- wide markdown tables scroll inside the document;
- question-card layout;
- the phone-width navigator.
120 tests pass.
**Reason**: owner asked to install Playwright and check the page (2026-11-28).

### 2026-11-28 [FEATURE] spec-001 W3: chat, approvals (page + Telegram), stop
**Files**: `product_desk/{agent_session,permissions}.py`, `product_desk/channels/{__init__,base,telegram}.py`, `product_desk/{app,projects,watcher}.py`, `product_desk/static/{index.html,desk.js}`, `pyproject.toml`, `tests/{test_agent_session,test_permissions,test_channels,test_telegram,test_chat_app}.py`, `tests/helpers/fake_sdk.py`, `tests/test_app.py`; docs: spec-001 spec/tasks/updates/brief, ROADMAP, README.
**Change**: chat with the Claude Code agent per project over the Agent SDK (subscription login), streamed replies and tool rows, approvals on the page and through Telegram (first answer wins, 10-min deny), questions and plans, git guard, Stop with drain, plain failures with Retry; per-turn cost from the SDK's running total. 110 tests pass.
**Reason**: owner asked to start W3 (2026-11-28).

### 2026-11-28 [DOCS] spec-001: sign-in decided (subscription login)
**Files**: `specs/001-desk-core/{spec,tasks,updates}.md`, `ROADMAP.md`, `HANDOFF.md`.
**Change**: decision recorded; R11 extended (API key removed from the agent's environment, warning on another credential source); T3.1 ticked.
**Reason**: owner chose the subscription login; the shell's `ANTHROPIC_API_KEY` would otherwise take precedence.

### 2026-11-28 [FEATURE] spec-001 W2: document pane and file watcher
**Files**: `product_desk/documents.py`, `product_desk/watcher.py`, `product_desk/app.py`, `product_desk/static/index.html`, `pyproject.toml`, `tests/{test_documents,test_watcher,test_server}.py`, `tests/test_app.py`, `tests/helpers/fake_render.py`; docs: spec-001 spec/tasks/updates/brief, ROADMAP, README.
**Change**: documents open in a sandboxed frame; `.md` rendered with the project's render command after a one-time OK (no shell), else in-browser markdown; file changes pushed over the project WebSocket within ~1 s, tagged own / turn / outside; pinned `websockets==16.0` (uvicorn refused every WebSocket without it). 65 tests pass.
**Reason**: owner said yes to W2 (2026-11-28).

### 2026-11-28 [FEATURE] spec-001 W1: server, config, readers, project switcher
**Files**: `pyproject.toml`, `.gitignore`, `product_desk/{__init__,__main__,app,config,prefs,projects,readers,navigator}.py`, `product_desk/static/index.html`, `scripts/desk.bat`, `tests/{conftest,test_app,test_config,test_readers,test_projects,test_prefs,test_generic}.py`, `tests/fixtures/sample_project/`; docs: spec-001 spec/tasks/updates, ROADMAP, README, CLAUDE.md.
**Change**: `python -m product_desk [project]` serves a switcher + navigator on 127.0.0.1 behind a guard (address, Host, Origin, per-launch WebSocket token); desk.yaml schema with plain errors and defaults; four readers; prefs with bypassPermissions refused; one session slot per project. 41 tests pass. Real run on sim-bench: 113 specs listed.
**Reason**: owner approved spec-001 and asked to start W1 (2026-11-28).

### 2026-11-28 [DOCS] spec-001: review fixes applied (A-K + accuracy); briefs updated
**Files**: `specs/001-desk-core/{spec,tasks,updates}.md` (+ HTML), `specs/001-desk-core/brief.html`, `specs/002-personas-feedback-review/brief.html` (new).
**Change**: R1 Host/Origin check + per-launch WebSocket token; R13 git changes forced to "ask" by a PreToolUse hook; R7 user settings; R9 questions and plan approval; R5 render without shell, OK'd once; R8 estimated context; R6 Bash changes marked, e2e in W6; R12 index + SDK resume; R4 switcher badge; class diagram markers, routes, readers and data classes; tasks D5, T5.3. Lint against this repo: 0 errors, 13 warnings. Browser render check not run (Playwright browsers not installed).
**Reason**: owner asked to apply the review and update the briefs (2026-11-28).

### 2026-11-28 [DOCS] spec-001: MessageChannel interface, Telegram the first channel
**Files**: `specs/001-desk-core/{spec,tasks,updates}.md` (+ HTML).
**Change**: `TelegramNotifier` replaced by `MessageChannel` interface (`channels/base.py`: `ApprovalRequest`, `ChannelReply`, `pump`) + `TelegramChannel` (`channels/telegram.py`) + `make_channel`; R9, plan, architecture, class diagram, code sketch, files, tasks T3.7-T3.8, decision. Lint against this repo: 0 errors, 13 warnings (unchanged kind).
**Reason**: owner wants other message channels possible later without changing the core (2026-11-28).

### 2026-11-28 [DOCS] spec-002: three open questions set as provisional decisions
**Files**: `specs/002-personas-feedback-review/{spec,updates}.md` (+ HTML).
**Change**: feedback.md in git; personas read the whole repo read-only; Ask all capped at $1.00 per click.
**Reason**: owner said to try and see (2026-11-28).

### 2026-11-28 [DOCS] spec-002 drafted: personas, feedback, code review; spec-001 gets architecture + code sketches
**Files**: `specs/002-personas-feedback-review/{spec,tasks,updates}.md` (+ HTML), `specs/001-desk-core/{spec,updates}.md` (+ HTML), `ROADMAP.md` (+ HTML).
**Change**: new spec-002 (15 requirements, W1-W4; brief.html still to write); spec-001 adds 3a Architecture and 4a Code sketches; roadmap row for spec-002.
**Reason**: owner asked for personas, easy feedback and code review in the desk, and architecture + code in every PRD (2026-11-28).

### 2026-11-28 [DOCS] Personas, code-review standard, PRD format with architecture + code sketches; feedback page
**Files**: `.claude/agents/{ceo,eng-lead,architect,app-designer,product-designer}.md`, `.claude/commands/code-review.md`, `docs/CODE_REVIEW_CHECKLIST.md`, `CLAUDE.md`; feedback page https://claude.ai/artifact/Jh3wMrdWcbeAdhPJFvaN6m.
**Change**: five read-only persona subagents (one per brief layer); `/code-review` adapted from sim-bench (checklist §1-§8 + new §9 local-web-tool security, Part 4 persona views); PRD format now eight sections (adds 3a Architecture, 4a Code sketches); a private feedback page (pin a spot, like / dislike / question a persona).
**Reason**: owner asked for personas to ask, architecture and code in every PRD, easy feedback, and sim-bench's review standard (2026-11-28).

### 2026-11-28 [DOCS] spec-001: Telegram approvals, UI mock link, first updates entry
**Files**: `specs/001-desk-core/{spec,tasks,updates}.md` (+ HTML).
**Change**: R9 adds approve / deny from the owner's Telegram chat; new `TelegramNotifier` row, class and task T3.7; decision and two risks; UI mock link (https://claude.ai/artifact/UGoWStn6pFAZ2cpCgaFT9i); updates.md gets its first dated entry.
**Reason**: owner asked for a UI mock with a phone view and the Telegram option (2026-11-28).

### 2026-11-27 [DOCS] Repo started; spec-001 drafted: desk core
**Files**: `CLAUDE.md`, `README.md`, `ROADMAP.md` (+ HTML), `CHANGES_LOG.md`, `specs/001-desk-core/{spec,tasks,updates}.md` (+ HTML), `specs/001-desk-core/brief.html`.
**Change**: project rules, README with the `desk.yaml` idea, roadmap with two stages, and spec-001 (15 requirements, 7 steps; W1-W3 = thin desk) generalised from sim-bench spec-121.
**Reason**: owner decision 2026-11-27 to make the desk a generic tool in its own repo.
