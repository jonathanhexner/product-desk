# Change Log

Every change, newest first: date, tag ([FEATURE]/[BUGFIX]/[REFACTOR]/[DOCS]/[TEST]/[CONFIG]/[PERF]), files, change, reason.

### 2026-12-28 [FEATURE] An honest workspace: true counts, dates, priority, specs as diagrams, a library (spec-012)
**Files**: `specs_board.py` (new), `library.py` (new), `status.py` (Decision.answer/asked/priority, NextStep.asked/priority, StatusStore.answered), `workspace.py` (notices since/priority/sorted, timeline specs and last_change), `voice.py`, `agent_context.py`, `app.py`, `static/{workspace,home,desk}.js`, `static/{workspace,home}.css`, `arch/` views, tests `test_honest.py`, `e2e/test_honest_e2e.py`, `e2e/test_desk_e2e.py`.
**Change**: a decision the agent marks answered stops counting. Every ask shows when it was asked and is sorted by priority, then age, with "Do first" on top. Each project's specs are read from the repo with their last git change: open specs changed in 30 days are in flight, older ones are folded under Stalled with dates, and a spec in the roadmap and in specs/ counts once (the board gets a Stalled lane). A spec opens as a page of numbers, a requirements bar and its diagrams, the full text one tap away. Each project gets a library: How it works (architecture views grouped, system picture on top, out-of-date views flagged), Roadmap, Reports (dated). A project folder with no change in 30 days says so. Chat turns on the subscription say "no charge" next to the API-price estimate.
**Reason**: owner, 2026-12-28: "8 PRDs in progress, 24 specs in progress. how can this be??", "8 items that need decision. is that really possible???", "why no dates", "maybe need some priority", "why does this cost anything", "how do I access the architecture documents". Trip Notebook's 5 already-answered decisions and Albumify's stale copy (no commit since 7 Nov) were the causes.

### 2026-12-28 [FEATURE] Claude's chat replies show as formatted text (spec-011)
**Files**: `static/desk.js` (mdRender, mdInline, reply), `static/index.html` (chat reply styles), `arch/subsystems/chat.md`, `tests/e2e/test_desk_e2e.py`.
**Change**: bold, italic, code, headings, lists (one level of nesting), quotes, rules, tables and http(s) links in Claude's replies show formatted, while streaming and in saved sessions. Built from DOM nodes only, so HTML in a reply shows as text and never runs; `javascript:` links stay text. Tables wrap to fit a phone; code blocks scroll inside the chat.
**Reason**: owner, 2026-12-28: "fix the markdown in chat replies too" (replies showed raw `**bold**`).

### 2026-12-28 [FEATURE] Start and ship an app from the phone (spec-010)
**Files**: `starter.py` (new), `check_app.py` (new), `config.py` (app, permission_mode, allow_commands), `app.py`, `agent_session.py`, `permissions.py` (trusted_command), `routes/projects.py` (app url), `routes/guard.py` (from_app_page), `prefs.py`, `phone.py` (PRODUCT_DESK_HOME), `static/{workspace,desk,phone}.js`, `static/workspace.css`, `static/index.html`, `arch/` views, tests `test_starter.py`, `e2e/test_starter_e2e.py`.
**Change**: "+ New app" on the Projects screen (name + idea) makes `D:\desk-apps\<name>` with git, desk.yaml and a CLAUDE.md for a plain phone-friendly web app, and sends the idea to that project's chat. "Open app ↗" serves the built app at `/app/<id>/` once it has an index.html. New apps edit files without a card and run the desk's own check command and plain git commands without a card; everything else still asks, and shell cards now lead with a plain sentence. A built app's page is refused by the guard when it calls the desk's API. Phone layout also on a phone held sideways; long names wrap.
**Reason**: owner, 2026-12-28: "this has been going on long enough... develop 3 simple apps and verify you can. just get it shipped." Ten tester agents found the first-message race (idea sent to the previous project), short-name dot-file leak, YAML-breaking names, approval overload and same-origin risk; all fixed.

### 2026-12-27 [BUGFIX] A late old home screen could paint over the projects
**Files**: `static/desk.js`, `static/workspace.js`.
**Change**: on first load desk.js leaves the first screen to the workspace whenever workspace.js is on the page, and every workspace screen cancels a pending spec-004 home render.
**Reason**: CI timed out waiting for the projects screen.

### 2026-12-27 [FEATURE] A feature opens as a decision brief (spec-009 R11)
**Files**: `status.py` (Brief, Option.implications), `workspace.py` (prd_sections, feature_brief), `agent_context.py`, `static/{workspace,feature,desk}.js`, `static/workspace.css`, `arch/subsystems/workspace.md`, tests.
**Change**: the first tab of a feature is a one-page brief, built like a management presentation: the ask (with the recommended option and the decision's own brief), key numbers, problem and background with links into the architecture, one large key chart, the decisions with each option's implications, the seven personas at a glance (tap for concerns and fixes), impact (product, engineering, business), risks (the brief's and each worried persona's), and "dive deeper" links. Until the agent writes `brief`, problem, background and impact come from the PRD. Views are grouped under one tab. A "Full width" button hides the navigator and chat. Diagrams start at a readable size (at least 80%) with Fit / − / 100% / +, and embedded documents grow to their own height.
**Reason**: owner, 2026-12-27: text didn't use the screen, charts too small, and the page wasn't built like a document brought to a CEO or head of engineering for approval.

### 2026-12-27 [BUGFIX] The first screen could be the old home on a fast machine
**Files**: `static/desk.js`, `static/workspace.js`, `tests/e2e/test_home_e2e.py`.
**Change**: the workspace draws the first screen itself when its script loads; desk.js's first-load call no longer decides it. Before, if the projects list arrived before workspace.js ran (CI), the old home showed instead of the projects.
**Reason**: CI failed on `test_home_shows_board_lists_and_actions`.

### 2026-12-27 [DOCS] Decision cards say "decision brief"
**Files**: `static/feature.js`.
**Change**: the card's first link reads "Read the decision brief first" (and "No decision brief linked yet").
**Reason**: the owner's term since 2026-12-26 (CLAUDE.md "Every ask comes with a decision brief").

### 2026-12-27 [BUGFIX] A web link given as a view's `file` opens in a new tab
**Files**: `status.py`, `tests/test_workspace.py`.
**Change**: a view whose `file` is an http(s) address is treated as `href` (decision briefs live as artifacts), instead of failing as a missing project file.
**Reason**: another session wrote decision-brief links that way; the tab said "not found".

### 2026-12-27 [BUGFIX] workspace.js did not parse
**Files**: `static/workspace.js`, new `tests/test_static_syntax.py`.
**Change**: an apostrophe inside a quoted string broke the script, so the new screens never loaded (pushed in d71e1cc, fixed minutes later). A test now runs `node --check` on every page script.
**Reason**: found while taking the report screenshots.

### 2026-12-27 [FEATURE] The owner's workspace (spec-009)
**Files**: new `product_desk/workspace.py`, `static/workspace.js`, `static/workspace.css`, `personas/{user,qa,ui-expert,data-engineer}.md`, `tests/test_workspace.py`, `tests/e2e/test_workspace_e2e.py`, `specs/009-workspace/spec.md`, `arch/subsystems/workspace.md`; changed `status.py`, `config.py`, `personas.py`, `app.py`, `__main__.py`, `routes/chat.py`, `agent_context.py`, `static/{desk,feature,phone}.js`, `index.html`, `arch/` views, browser tests.
**Change**: the desk opens on the projects (what's left, what needs you); each project has a timeline (needs you, in flight, coming up, done by day with screenshots); "Needs you" sits on top of the navigator and is the phone's middle tab; every screen has an address, Back and breadcrumbs; a feature has tabs (Summary, PRD, its views with changed boxes marked, Screens, Opinions, Notes) with a quick note and "Chat about this feature"; seven personas write opinions by themselves at every stage change; decision cards show their guide link first. Status files gain `prd`, `views`, `shots`, `history`, `next[].ask`; bad entries are dropped instead of failing the page.
**Reason**: owner, 2026-12-26: too much dumped on the first screen, no way back, personas misunderstood, every feature needs its views and a simple way to give feedback; answers r1-r6 on the mock.

### 2026-12-25 [BUGFIX] PRD links "not found"; diagrams blank on the phone
**Files**: `product_desk/readers.py`, `static/desk.js`, `tests/test_readers.py`.
**Change**: `md_table` links now resolve relative to the file holding the table, as Markdown does (trip-notebook's `prds/README.md` links `0001-x/prd.md`; all 91 PRDs failed to open). Diagrams on a phone now fit the screen width, with an "Enlarge diagram" button (2.5x, centred, scrolls sideways) instead of drawing at full size (a 2260px system diagram showed only an empty corner).
**Reason**: owner, 2026-12-25, from the phone: "md file missing", "where are all the flow charts and diagrams?"

### 2026-12-25 [BUGFIX] Phone: tab bar lost on Browse; blank-looking Home while loading
**Files**: `product_desk/static/index.html`, `static/home.js`.
**Change**: a long roadmap status label (no wrapping) made the Browse list 1227px wide, so the phone zoomed out and the fixed tab bar left the screen; labels now wrap and status pills clamp to two lines at most 45% wide. Home shows "Loading the project page…" instead of "Pick a document in the navigator." during the 2-4 s it takes to load.
**Reason**: found while taking real phone screenshots for the owner's setup guide.

### 2026-12-25 [FEATURE] App icon for the phone home screen
**Files**: new `product_desk/static/manifest.json`, `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png`, `favicon.png`; changed `static/index.html`.
**Change**: a web app manifest (standalone, theme colour) and icons (three linked view cards on the accent blue). The manifest has no `start_url`, so a home-screen icon opens the exact page it was added from, launch token included.
**Reason**: owner, 2026-12-25: "Add to home screen" gave a broken icon, because the page had none.

### 2026-12-20 [CONFIG] Start the desk and the voice door at sign-in
**Files**: new `scripts/desk-autostart.bat`.
**Change**: starts the desk (`--no-browser`, phone access from prefs) and `product_desk.voice`, minimized; the owner's Startup folder has a shortcut to it (a sign-in task needs admin rights). Tailscale keeps the serve and funnel settings across restarts.
**Reason**: owner, 2026-12-20 (report t4): the phone link must work after a restart.

### 2026-12-20 [FEATURE] The voice door for ChatGPT (spec-006, first cut)
**Files**: new `product_desk/voice.py`, `tests/test_voice.py`; changed `agent_context.py` (inbox), `arch/` (voice module, phone subsystem, data, deploy).
**Change**: a separate MCP server (streamable HTTP, stateless) on 127.0.0.1:8767 at `/voice/<secret>/mcp`, published by `tailscale funnel` on port 8443 only. Tools: list_projects, project_status, whats_new, open_decisions, answer_decision (spoken label maps to the option id), add_request (appends to `.desk/inbox.md`). No tool starts runs, merges or edits. DNS-rebinding protection limits Host to the tailnet name. The agent is told to pick up and tick inbox lines.
**Reason**: owner r7, r22, r23: talk to the desk from ChatGPT's voice while driving; test through a Funnel door first.

### 2026-12-20 [FEATURE] The agent knows the desk's conventions (spec-005)
**Files**: new `product_desk/agent_context.py`; changed `agent_session.py`, `app.py`, `arch/` (chat subsystem, modules), `tests/test_status.py`.
**Change**: every desk chat now uses Claude Code's own system prompt (as the CLI does) plus a short section built from desk.yaml: keep `<status_dir>/<id>.json` per feature (schema, lifecycle steps), read the owner's answers file and never write it, update the views and run `views generate / check / stamp`.
**Reason**: the feature pages and views must stay current without the owner asking each time.

### 2026-12-20 [FEATURE] Architecture views and CI (spec-005, part 2)
**Files**: new `product_desk/views.py`, `arch/` (views.yaml + 19 views), `.github/workflows/ci.yml`, `tests/test_views.py`; changed `readers.py` (views reader), `config.py` (Views in the default navigator), `static/desk.js` + `home.js` (stale / unchecked badges), `tests/test_config.py`.
**Change**: `arch/views.yaml` lists the main modules (path globs) and the views (system, subsystems, flows, sequence, states, data, contracts, classes, module graph, deploy, mock, decision log, PRDs). `python -m product_desk.views generate` writes the code-derived views (JSON Schema of pydantic contracts, Python class diagrams, module import graph); `check` fails when a view's modules changed since the commit it was checked at, or a module has no view; `stamp` marks views checked. The navigator's Views list shows "stale" / "unchecked". CI on GitHub Actions (Windows): views check + tests.
**Reason**: owner, 2026-12-20: views are the essence of the product; every feature updates them (round 2: in the repo, generated where possible, stale blocks the build; GitHub Actions on Windows).

### 2026-12-20 [FEATURE] The desk on the phone, and a page per feature (spec-005, part 1)
**Files**: new `product_desk/phone.py`, `product_desk/status.py`, `product_desk/static/phone.js|css`, `product_desk/static/feature.js|css`, `tests/test_phone.py`, `tests/test_status.py`, `tests/e2e/test_phone_e2e.py`, `tests/fixtures/sample_project/.desk/status/002-search.json`; changed `routes/guard.py`, `prefs.py`, `config.py`, `app.py`, `__main__.py`, `watcher.py`, `routes/hub.py`, `static/home.js`, `static/desk.js`, `static/index.html`, two e2e phone tests.
**Change**: `--phone` points `tailscale serve` at the desk (still bound to 127.0.0.1); the guard lets in the tailnet name only with one of the owner's Tailscale logins (Funnel requests carry none and are refused); the launch token is kept in `~/.product_desk/secrets.json` so the phone's link survives restarts. At 700 px and below the page shows one pane at a time with Home / Browse / Chat tabs and a badge when an approval waits. Feature pages: Claude keeps `<status_dir>/<id>.json` (headline, stages, now, next steps you / Claude, decisions, details, links); the desk draws the page, saves taps to `<id>.answers.json`, lists "In flight" cards on Home and refreshes when the file changes. desk.yaml gains `status_dir` and `lifecycle` (default 9 steps).
**Reason**: owner, 2026-12-19/20: a web app on the phone; per-PRD pages like the hand-built trip-notebook desk, generated; round 2/3 answers: Tailscale first, phone opens on the project page, full desk from his own devices.

### 2026-12-20 [DOCS] Autonomous desk plan (ask once, then build)
**Files**: new `docs/AUTONOMOUS_DESK.md` (+ `.html`).
**Change**: plan for specs 005-008: decisions database with cards, inbox, history and notifications; autonomous loop (PRD, build and real-use review rounds of three agents each, rework cap, feature queue, standing autonomy policy); the desk on the phone (installable app, tunnel, daily update; Play Store later); ChatGPT voice. Maps each need to what the desk already has.
**Reason**: owner, 2026-12-19/20: ask the questions once, then work on alone; questions as pictures on the phone; a phone app tomorrow. Revised 2026-12-20: cloud service on Supabase (Postgres, sign-in with Google / GitHub / email, live updates), runner on the PC, our own Claude login for now.

### 2026-12-18 [FEATURE] Home screen in the document pane (spec-004)
**Files**: new `product_desk/static/home.js`, `product_desk/static/home.css`, `tests/e2e/test_home_e2e.py`, `specs/004-home-screen/*`; changed `product_desk/static/desk.js`, `product_desk/static/index.html`, `tests/e2e/test_actions_e2e.py`, `ROADMAP.md`, `README.md`.
**Change**: with no document open the pane shows project tiles with progress bars, a status board (lanes from the navigator's status text), list counts, recent sessions with Resume and the action buttons; a Home button brings it back. Action tests now find buttons inside the chat's `#actions`.
**Reason**: owner, 2026-12-18: the desk felt "too close to reading a document"; "add a visual home screen" ("just do it").

### 2026-12-18 [DOCS] W7 close-out: spec-001 Implemented, REVIEW.md, roadmap 2.4 / 2.5 / 3.5
**Files**: new `specs/001-desk-core/REVIEW.md`; changed `specs/001-desk-core/{spec,tasks,updates}.md`, `specs/001-desk-core/brief.html`, `specs/002-personas-feedback-review/{spec,tasks,updates}.md`, `specs/003-ask-from-page/{spec,tasks,updates,REVIEW}.md`, `ROADMAP.md`, `TODO.md`, regenerated `.html`.
**Change**: real checks on a throwaway copy of sim-bench with only its desk.yaml (navigator, document, chat, persona from a picked heading, feedback, real `/code-review`, switcher badge; ~$1.25); self-review of spec-001 (1 High fixed, Medium / Low in TODO.md); spec-001 Implemented with the owner's Telegram tap (R9) open; spec-003 stays Code Review.
**Reason**: owner decisions 2026-12-18 (second project = sim-bench; sync spec-003 first).

### 2026-12-18 [BUGFIX] Code review panel read older REVIEW.md layouts as 0 findings (spec-002 R10, R12)
**Files**: `product_desk/review.py`, `tests/test_review.py`.
**Change**: reads `**F2 (high)**` tags anywhere in a line and treats a `### §N <area> — fail` section without its own High finding as a High finding; decisions written back as `[Status: ...]`.
**Reason**: found on the 3.5 real check: a fresh review with 4 High findings showed "0 findings, no open High" and left Mark Implemented enabled.

### 2026-12-18 [BUGFIX] Telegram bot token in the console log; page inputs refuse unknown fields (spec-001 review H1, M1)
**Files**: `product_desk/channels/telegram.py`, `product_desk/actions.py`, `product_desk/routes/projects.py`, `tests/test_telegram.py`, `tests/test_generic.py`.
**Change**: httpx kept to warnings (its INFO line printed the Bot API URL with the token); `extra="forbid"` on `AddProject` and `RunAction`; the generic test also scans `.md` / `.yaml` and names trip-notebook.
**Reason**: CODE_REVIEW_CHECKLIST §9 (secrets never in logs) and §6.

### 2026-12-18 [FEATURE] spec-003 synced with Stage 2 + spec-002; L1 L3 L4 L5
**Files**: new `product_desk/routes/{__init__,guard,hub,projects,documents,chat}.py`; changed `product_desk/app.py` (472 → 134 lines), `product_desk/permissions.py`, `product_desk/agent_session.py`, `product_desk/static/{desk.js,ask_bridge.js,index.html}`, `tests/test_{permissions,chat_app,agent_session}.py`, `tests/e2e/test_ask_e2e.py`.
**Change**: Ask turns deny Edit / Write (L5); no Ask toggle when the picker failed to load, with a note (L3); markdown headings get ids (L4); feedback buttons work in Ask mode and picked text leaves them out; routes moved into `product_desk/routes/` (L1). 284 tests pass.
**Reason**: owner 2026-12-18: "sync it with the latest activities" before his own try of spec-003.

### 2026-12-18 [FEATURE] Ask a persona (spec-002 W1, roadmap 3.1)
**Files**: new `product_desk/personas.py`, `product_desk/personas_api.py`, `product_desk/personas/*.md` (5), `product_desk/static/personas.js`, `product_desk/static/personas.css`, `tests/test_personas.py`, `tests/e2e/test_personas_e2e.py`; changed `product_desk/permissions.py` (`ReadOnlyGuard`), `product_desk/config.py` (`personas:`), `product_desk/app.py` (+3 lines), `product_desk/static/desk.js` (+1 line, `window.DeskAsk`), `product_desk/static/index.html` (+2 lines), `pyproject.toml` (package data), `tests/test_config.py`, `specs/002-personas-feedback-review/{spec,tasks,updates}.md`.
**Change**: persona picker + "Ask persona" under the chat box; asks one persona or all five about the picked section or the open document; each persona turn is its own read-only Claude Code process (`--agent`, only Read/Grep/Glob, guard on every tool); $1.00 cap per click; answers as cards (verdict, likes, concerns + fixes, questions). 240 tests pass; one real check (~$0.10).
**Reason**: spec-002 approved by the owner 2026-12-18; trial settings: personas read-only, Ask all capped at $1.00.

### 2026-12-18 [FEATURE] Like / Dislike / Question on every section (spec-002 R5-R8, roadmap 3.2)
**Files**: new `product_desk/feedback.py`, `product_desk/static/feedback_bridge.js`, `product_desk/static/feedback.js`, `product_desk/static/feedback.css`, `tests/test_feedback.py`, `tests/e2e/test_feedback_e2e.py`; changed `product_desk/app.py` (+4 lines: router, script injection, revise note), `product_desk/static/desk.js` (+4: feedback script in markdown pages, `desk:doc` event), `product_desk/static/index.html` (+2), `specs/002-personas-feedback-review/{spec,tasks,updates}.md`.
**Change**: buttons under each `##`/`###` section and `[data-feedback]` region in the document pane; the desk page asks for an optional note and saves to `feedback.md` next to the document; "Feedback (n)" list with Remove; Edit turns name feedback.md. 236 tests pass.
**Reason**: Stage 2 feature 3.2; spec-002 approved by the owner 2026-12-18 (feedback.md kept in git).

### 2026-12-18 [FEATURE] spec-002 W3: code review on the desk, PRD format check (roadmap 3.3, 3.4)
**Files**: new `product_desk/review.py`, `product_desk/review_api.py`, `product_desk/prd_check.py`, `product_desk/static/review.js`, `product_desk/static/review.css`, `tests/test_review.py`, `tests/test_prd_check.py`, `tests/test_repo_docs.py`, `tests/e2e/test_review_e2e.py`, `tests/fixtures/reviews/sample_REVIEW.md (made-up)`; changed `product_desk/app.py` (+2 lines), `product_desk/readers.py` (+4: `NavItem.warning`), `product_desk/static/desk.js` (+2: badge, `DeskDoc.open`), `product_desk/static/index.html` (+2 tags), `.claude/commands/code-review.md`, `specs/002-personas-feedback-review/{tasks,updates}.md`.
**Change**: review panel for any document in a spec folder: findings from REVIEW.md with Accept / Waive (reason required) / Fix (agent turn), Run code review (`/code-review specs/NNN-x`, then REVIEW.md opens), Mark Implemented refused while a High finding is open; routes `GET /api/review`, `POST /api/review/{run,decide,implemented}`. Navigator badge on specs missing any of the eight PRD sections. 243 tests pass.
**Reason**: spec-002 approved by the owner 2026-12-18; roadmap 3.3 and 3.4.

### 2026-12-18 [FEATURE] W5 one-click actions (spec-001 R13, roadmap 2.2)
**Files**: `product_desk/actions.py` (new), `product_desk/static/actions.js` (new), `product_desk/static/actions.css` (new), `product_desk/config.py`, `product_desk/app.py` (+2 lines), `product_desk/static/index.html` (+3 lines), `tests/test_actions.py` (new), `tests/e2e/test_actions_e2e.py` (new), `specs/001-desk-core/{spec,tasks,updates}.md`, `ROADMAP.md`.
**Change**: action buttons from desk.yaml `actions:` above the chat box; `{input}` asks for text, `needs_approval` asks on the page (and the server refuses unconfirmed); `GET /api/actions`, `POST /api/actions/{id}`; default list Draft spec / Code review / Push branch when desk.yaml has none. 190 tests pass.
**Reason**: Stage 2 greenlit by the owner, 2026-12-18; default list per owner decision of the same day.

### 2026-12-18 [FEATURE] W4 sessions: session list per project, continue a session after a restart (spec-001 R12)
**Files**: new `product_desk/transcripts.py`, `product_desk/sessions_api.py`, `product_desk/static/sessions.js`, `tests/test_transcripts.py`, `tests/e2e/test_sessions_e2e.py`; changed `product_desk/agent_session.py` (`on_session`, `resume`), `product_desk/app.py` (3 lines: store, factory wrap, router), `product_desk/static/desk.js` (`desk:event`, `session_switched`), `product_desk/static/index.html` (session picker, script tag), `specs/001-desk-core/{spec,tasks,updates}.md`.
**Change**: the desk keeps an index of its chat sessions per project in `~/.product_desk/sessions/`; a "Session" picker above the chat lists them, opens one (last 40 texts read from the SDK's transcript) and continues it through the SDK's `resume`, or starts a new conversation. 193 tests pass; real resume check done.
**Reason**: Stage 2 feature 2.1, greenlit by the owner 2026-12-18.

### 2026-12-18 [FEATURE] W6 layouts and roles (feature 2.3)
**Files**: new `product_desk/layout.py`, `product_desk/static/layout.js`, `product_desk/static/layout.css`, `tests/test_layout.py`, `tests/e2e/test_layout_e2e.py`; changed `product_desk/prefs.py`, `product_desk/app.py`, `product_desk/static/desk.js`, `product_desk/static/index.html`, `tests/test_prefs.py`, `specs/001-desk-core/{spec.md,tasks.md,updates.md,brief.html}`, `ROADMAP.md`, `README.md`.
**Change**: Role picker (briefs open at the role's anchor from `desk.yaml` `roles`), navigator show / hide, chat as an open / close panel in every role (remembered; "N waiting" on its button), pane widths by splitter, pinned documents; all saved in `~/.product_desk/prefs.json` through `PUT /api/prefs`, which accepts only layout, role and pinned. 203 tests pass.
**Reason**: Stage 2 W6, greenlit 2026-12-18; owner decision that no role hides the chat.

### 2026-12-18 [DOCS] Owner decisions recorded; main created; public repo; Telegram wired
**Files**: `ROADMAP.md`, `specs/001-desk-core/spec.md`, `specs/002-personas-feedback-review/spec.md`, `CHANGES_LOG.md`; outside the repo: `~/.product_desk/prefs.json` (telegram channel, trip-notebook added), `.desk/desk.yaml` in trip-notebook and sim-bench.
**Change**: the owner answered 9 questions on the status page (claude.ai/artifact/87xfKuPmkd8NwZmKygxE7E). Pipeline work committed; `main` created and pushed to github.com/jonathanhexner/product-desk (public; history scanned for secrets first, none found). Telegram channel reuses the owner's existing bot (token and chat id read from the Claude Code Telegram plugin's files); a real test message was sent. spec-002 approved. CEO-role question settled: chat in every layout as an open / close panel. 182 tests pass.
**Reason**: owner decisions, 2026-12-18.

### 2026-12-06 [FEATURE] Pipeline shared core: safe editing of run.yaml, tests run by the desk, owner-only decisions
**Files**: new `product_desk/pipeline/{owner,testcmd}.py`, `.desk/skills/desk-security/SKILL.md`; changed `product_desk/pipeline/{config,runner,agent,plan,page,__main__}.py`, `.claude/skills/desk-{build,verify,plan-tests}/SKILL.md`, `docs/PIPELINE.md`, `.gitignore`, `tests/test_pipeline.py`.
**Change**:
- **Editing:** run.yaml may be edited freely, and `check` validates it (structure, skills, test command). Safety fields need the owner's `approve-plan` before a run starts: project, gates, stops, build stages, test command, code-stage skills, budgets over the caps.
- **No shell for any stage:** the desk runs the test command itself (argument list, no shell, timeout). A failing build gets one fix round, and the tests decide pass or fail.
- **Guard on every tool call:**
  - reads only in the project or worktree;
  - search patterns must be relative;
  - writes only in the worktree, never in `.claude`, `.git`, `.desk`, `.mcp.json` or a top-level `conftest.py`.
- **Settings:** stages load no settings files; the project's CLAUDE.md is passed as text.
- **Owner decisions:** gates, answers, overrides and approvals live outside the project (`~/.product_desk/runs`). The owner commands (`approve`, `answer`, `override`, `approve-plan`) need "yes" typed at a terminal.
- **Runner:** one writer per file; a lock per run; atomic `state.json`; a run-wide spend cap (default $15).
- **Commands:** `list` and `clean` (removes the worktree). `.desk/runs` and `.desk/context` are git-ignored.
- **Tests:** 182 pass.
- **Real checks:**
  - a product-desk run, edited to add a custom security persona (`check` first caught its missing skill);
  - a full build on a toy project: the plan needed approval, an agent shell couldn't approve, the build was tested by the desk, verify passed, and the worktree was cleaned.

**Reason**: the owner asked for a shared core before choosing skill/CLI or MCP. The self-review and the security persona found these holes: a bypassable shell check, settings hooks a build could plant, the test program resolved from the worktree, an approval fingerprint without the project, self-approval, a state.json race, worktrees left behind.

### 2026-12-05 [CONFIG] Agent runs the installed Claude Code CLI by default
**Files**: new `product_desk/claude_cli.py`, `tests/test_claude_cli.py`; changed `product_desk/{prefs,agent_session,app,__main__}.py`, `product_desk/pipeline/{agent,__main__}.py`, `docs/PIPELINE.md`.
**Change**:
- New `cli` setting in prefs.json: `installed` (default), `bundled`, or a path to claude.exe. The pipeline also takes `--cli`.
- `installed` finds `claude` on PATH. npm's `claude.cmd` is resolved to the `claude.exe` it starts, because the SDK refuses batch files.
- If no installed CLI is found, the SDK's bundled copy is used, with a warning.
- Both the desk chat and the pipeline pass it as `cli_path`, and the CLI in use is printed at startup.
- **Real check:** "installed" reports version 2.1.295 and "bundled" 2.1.332, both with key source "none" (subscription login). The pipeline planner ran through the installed CLI.
- 170 tests pass.

**Reason**: the owner asked to use the Claude Code CLI installed on the PC, by default (2026-12-05).

### 2026-12-05 [FEATURE] Pipeline POC: fixes from the newcomer trial; runs in the desk navigator
**Files**: `product_desk/pipeline/{config,runner,agent,plan,page,__main__}.py`, `product_desk/{config,readers}.py`, `.claude/skills/desk-{planner,integrator,cartographer}/SKILL.md`, `docs/PIPELINE.md`, `tests/test_pipeline.py`, `tests/test_readers.py`, `tests/test_config.py`.
**Change**:
- **Trial:** a fresh agent with only the guide took 5 requests through the pipeline on a clone of Albumify, for about $20.
- **Running order:** cheap stops come first (intake, then the program manager), so the other personas aren't paid for after a stop.
- **After a stop:** the product lead always runs and explains it. `--override` overrules a stop; `--answer` alone re-asks the stage that stopped.
- **Final status:** runs end as done / stopped / failed (a build or verify "fail" fails the run), and the graph shows verdict colours.
- **Page:** the summary comes first.
- **Test command:** `--test-command` sets it, it is checked to exist before the run, and plan, build and verify are told the exact allowed command.
- **Worktrees:** created under `~/.product_desk/wt/<id>`, with git's long-path option, because the Windows path limit broke builds. Git's own error is shown.
- **Shared map:** `.desk/context/map.json` is shared between runs.
- **CLI:** per-stage progress lines, less log noise.
- **Desk:** a `runs` navigator reader lists runs, by default for projects without a desk.yaml.
- **Planner:** chooses the full ceremony less often.
- **Tests:** 162 pass.
- **Real build check:** the export tool was built and verified in a worktree; its 6 tests pass.

**Reason**: the newcomer trial found that build couldn't run tests, a "done" status hid failures, Windows path limits broke worktrees, stops were wasteful and silent, and some commands were undocumented.

### 2026-12-05 [FEATURE] Persona pipeline POC: DAG of skills, one page per run
**Files**: new `product_desk/pipeline/{__init__,__main__,config,plan,runner,agent,output,page,skills}.py`, `.claude/skills/desk-*/SKILL.md` (13), `docs/PIPELINE.md`, `tests/test_pipeline.py`.
**Change**:
- `python -m product_desk.pipeline go "<request>" --project <folder>`.
- A planner stage picks a template (understand / change / full). The desk writes and checks `run.yaml`: no cycles, required stages kept, only `full` builds.
- The runner runs stages in parallel where their inputs allow, through Claude Code (Agent SDK, subscription login).
- Each stage follows a skill and returns a verdict, 5-10 bullets of at most 20 words, questions and mermaid diagrams. The limits are enforced with one retry, then trimmed.
- Outputs are written once by the runner. Gates pause for the owner; a drop / park verdict stops the run; a cache skips unchanged stages.
- Build stages work only in a git worktree, may run only the test command, and are never allowed to push.
- `index.html` per run: the stage graph, the product lead's summary, a tab per persona, all diagrams.
- 14 tests with a fake agent; 154 pass in total.
- First real run: an "understand" run on a clone of Albumify, 6 stages, about $3.58. Diagrams now render at full size.

**Reason**: the owner asked (2026-12-05) for a working POC of a skills-per-persona pipeline, run from a config file the AI writes, focused on helping the user understand the project. The owner waived the spec for the POC ("not critical the specs now").

### 2026-12-04 [FEATURE] spec-003 built: ask and edit from the page (Code Review)
**Files**:
- new: `product_desk/ask.py`, `product_desk/static/ask_bridge.js`, `tests/test_ask.py`, `tests/e2e/test_ask_e2e.py`, `specs/003-ask-from-page/REVIEW.md`, `TODO.md`;
- changed: `product_desk/app.py`, `product_desk/static/{desk.js,index.html}`, `tests/test_chat_app.py`, `specs/003-ask-from-page/{spec,tasks,updates}.md` (+ HTML), `specs/003-ask-from-page/brief.html`, `ROADMAP.md` (+ HTML), `docs/roadmap.html`.

**Change**:
- An Ask toggle on the document bar. In Ask mode a click (or Enter) on any element picks it, and the About chip names the file, section, kind and text.
- Ask and Edit send one agent turn. The server checks the target, keeps the path inside the project and names the `.md` source for edits.
- The picker is added to HTML when it is served and inlined into markdown pages; files on disk are unchanged.
- 22 new tests; 140 pass. Real agent checks:
  - Asks on sim-bench and product-desk documents;
  - Edits with approval and refresh on copies of a sim-bench spec and `docs/roadmap.html`.
- `/code-review`: 0 High. Persona concerns fixed: a fixed list of kinds, no quote marks in headings and labels, the chip shows all the text sent, Enter picks, contrast, touch sizes.
- Follow-ups L1-L6 are in `TODO.md`.

**Reason**: owner approved spec-003 and asked to build it (2026-12-04).

### 2026-12-04 [DOCS] spec-003 drafted: ask and edit from the page
**Files**: `specs/003-ask-from-page/{spec,tasks,updates}.md` (+ HTML), `specs/003-ask-from-page/brief.html`, `ROADMAP.md` (+ HTML), `docs/roadmap.html`.
**Change**: new spec (9 requirements, ~1 day): Ask mode in the document pane; click any element to ask the agent or request an edit; picker added when documents are served; server builds the prompt. Lint 0 errors, 0 warnings. Added to the roadmap table and the roadmap page.
**Reason**: owner asked to click any element to ask or edit, and to write the required spec first (2026-12-04).

### 2026-12-04 [DOCS] Roadmap page: drill-down and Ask / Edit on diagrams
**Files**: `docs/roadmap.html`.
**Change**: System design tab: click a box to open its lower-level design below (level 1 -> level 2). Every box at both levels opens an Ask / Edit panel that copies a prompt naming the element for Claude Code. Checked in Chromium: drill-down, panel, clipboard text, no page errors.
**Reason**: owner asked for system then lower-level diagrams, clickable to ask and edit.

### 2026-12-04 [DOCS] Interactive roadmap page
**Files**: `docs/roadmap.html` (new), `ROADMAP.md` (+ HTML).
**Change**: hand-written page with six tabs: Overview, Product mock (today / finished toggle, status-coloured parts), System design, Subsystems (A-G), Roadmap (PRD steps in order; one-agent vs parallel-agents view), Work breakdown. All tabs drawn from one feature list. Checked in Chromium: no page errors, no side scroll at 390 px.
**Reason**: owner asked for a roadmap that looks like the product: tabs, mock, system and subsystem diagrams, PRD steps in order.

### 2026-12-04 [DOCS] ROADMAP status refresh
**Files**: `ROADMAP.md` (+ HTML).
**Change**: rewritten as a work breakdown: one row per feature, colour key (done / built / partly / to do / waiting on owner), mermaid breakdown tree, parallel-agent plan with time and cost; specs, decisions and open questions kept. Test suite re-run: 120 passed.
**Reason**: owner asked for an updated roadmap and the status.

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

## 2026-12-26 [DOCS]
- Files: CLAUDE.md, TODO.md
- Change: new mandatory rule "Every decision comes with a guide"; TODO item for the desk to require and show guiding information on decision cards.
- Reason: owner feedback; a clean-up approval was asked as bare text (trip-notebook 0096).

## 2026-12-26 [DOCS]
- Files: docs/DECISION_GUIDES.md, TODO.md
- Change: the decision-guide checklist (two maps, approve-means box, no internal IDs, one answer place, three pre-owner checks, one open-asks list, notify on change).
- Reason: lessons from two projects approval rounds, owner request.

## 2026-12-26 [DOCS]
- Files: CLAUDE.md, docs/DECISION_GUIDES.md
- Change: the guide rule becomes "Every ask comes with a decision brief": written for the owner as head of engineering, CEO and product lead; product/engineering/business sections, verdict first, full checklist mandatory.
- Reason: owner approval and reframing, 2026-12-26.
