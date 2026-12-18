# spec-001 — Code review

**Status:** Passed (0 open High; 1 High found and fixed) · **Date:** 2026-12-18 · **Base:** `main` `29a048b` + branch `closeout/w7` · **Checklist:** `docs/CODE_REVIEW_CHECKLIST.md` · **Reviewer:** self-review (the agent that closed out W7 and fixed what it found; it did not build W1-W6). Treat it as a self-review, not an independent one.

Tests run now: `.venv/Scripts/python -m pytest -q` → all pass on Windows (count in updates.md, 2026-12-18), Chromium for `tests/e2e`.

## Part 1: How it works

| Module | Role |
|---|---|
| `__main__.py`, `scripts/desk.bat` | Start on 127.0.0.1, per-launch token, open the browser |
| `app.py` (134 lines) | `create_app`: one registry, the phone channel (`pump`), the routers, the guard in front |
| `routes/guard.py` | `LocalOnly`: client address, `Host`, `Origin`, WebSocket token (R1) |
| `routes/hub.py` | `ProjectHub`: file watcher, sockets, chat history replayed on reconnect, approvals to the phone |
| `routes/projects.py`, `routes/documents.py`, `routes/chat.py` | Projects + prefs + roles; navigator + documents + raw file; the project WebSocket |
| `config.py`, `prefs.py`, `projects.py` | `desk.yaml` schema; owner prefs (`PrefsUpdate` is all the page may change); projects and one `AgentSession` each |
| `readers.py`, `navigator.py`, `documents.py`, `watcher.py`, `layout.py` | Navigator readers; documents and the render command (no shell); file changes; role anchors |
| `agent_session.py`, `permissions.py`, `claude_cli.py` | The SDK client per project; `PermissionBroker` (page / phone answers, git guard, Ask-turn guard) |
| `channels/` | `MessageChannel`, `pump`, `TelegramChannel` |
| `transcripts.py`, `sessions_api.py`, `actions.py` | Session index and resume (W4); one-click actions (W5) |
| `static/` | `index.html`, `desk.js` (panes, chat, Ask), `sessions.js`, `actions.js`, `layout.js` |

Dependency direction: `app.py` → `routes/*` and feature routers → helpers (`config`, `documents`, `agent_session`, ...) → pydantic / SDK. FastAPI is imported only by `app.py`, `routes/*` and the `*_api` / router modules; helpers test without it. Nothing imports `app.py` except `__main__` and tests (checked with grep).

Data flow: page → HTTP routes / WebSocket (guarded) → `AgentSession.send` → SDK → CLI subprocess in the project folder → `can_use_tool` → `PermissionBroker` → card on the page and on Telegram → first answer wins → events back through `ProjectHub.emit` → every page; `FileWatcher` → `files` events → the page reloads the navigator and the open document.

## Part 2: Findings

### High

| # | Finding | Evidence | Status |
|---|---|---|---|
| H1 | The Telegram bot token reached the console log: httpx logs every request URL at INFO, `__main__` logs at INFO, and the Bot API URL holds the token (§9 "secrets never in logs") | `channels/telegram.py:31` (`base_url=.../bot{token}/`); httpx `_client.py` "HTTP Request: ..." at INFO | Fixed 2026-12-18: httpx kept to warnings in `channels/telegram.py`; `tests/test_telegram.py::test_token_never_in_logs` fails without the fix. Nothing was written to a file or the repo; the owner may still want to rotate the token if a console log was shared |

### Medium

| # | Finding | Evidence | Status |
|---|---|---|---|
| M1 | Page input models `AddProject` and `RunAction` accepted unknown fields (§6 `extra="forbid"`) | `routes/projects.py` `AddProject`; `actions.py` `RunAction` | Fixed 2026-12-18 |
| M2 | `app.py` was 472 lines mixing the guard, the hub and every core route (§1) | spec-003 L1 | Fixed 2026-12-18: `routes/` package, `app.py` 134 lines; tests unchanged and green |
| M3 | R9's phone path has never been tried for real: only a fake Bot API and an outbound test message | spec R9 ◐; `tests/test_telegram.py` (fake) | Open: needs the owner's tap on one approval (TODO.md) |
| M4 | The git guard covers commit / push / merge / rebase / reset / tag / branch -d; `git checkout -- .`, `git restore`, `git clean -f` and `git stash drop` also lose work but are not forced to ask | `permissions.py` `GIT_CHANGES` | Open (TODO.md). They still ask unless the project's rules allow them |
| M5 | WebSocket messages other than `ask` (prompt, approve, deny, stop, retry) are read from a dict without a schema; odd types are coerced or ignored rather than refused with a plain error (§6) | `routes/chat.py` `handle` | Open (TODO.md) |

### Low

| # | Finding | Evidence | Status |
|---|---|---|---|
| L1 | `static/desk.js` is 351 lines (>300): panes, chat and Ask in one script | `wc -l` | Open (TODO.md) |
| L2 | The switcher's "N waiting" badge updates on page load, not live; the real check needed a reload to show it | real check 2026-12-18 (updates.md) | Open (TODO.md) |
| L3 | Action buttons don't refresh live when desk.yaml changes (noted in W5) | spec-001 updates.md, W5 | Open (TODO.md) |
| L4 | `brief.html` still showed the W1-W3 state | `brief.html` chips and timeline | Fixed 2026-12-18 |
| L5 | `tests/test_generic.py` skipped `.md` / `.yaml` files in the package (the default persona files) | `tests/test_generic.py` | Fixed 2026-12-18 (also names trip-notebook) |
| L6 | `agent_session.py` is 301 lines, at the limit; one responsibility (the SDK session) | `wc -l` | Accepted 2026-12-18 |

## Part 3: Verdict per area

| § | Area | Verdict | Notes |
|---|---|---|---|
| 1 | Structure | pass-with-followup | M2 fixed; L1, L6 |
| 2 | Code quality | pass | No bare `except`; each `except Exception` is at an I/O or channel edge with a comment; no prints; logging only |
| 3 | Naming, packages | pass | Full imports; `routes/` groups the route modules; `__all__` on the new modules |
| 4 | Layering | pass | No reverse imports; framework at the edge; prefs written only through `Prefs.save` in one process; nothing project-specific (`tests/test_generic.py`) |
| 5 | Testability | pass-with-followup | Inventory below; real checks on two projects plus the sim-bench copy; M3 open |
| 6 | Boundary contracts | pass-with-followup | desk.yaml and prefs validated with `extra="forbid"` and plain errors naming the key; M1 fixed; M5 open |
| 7 | Documentation | pass | spec, tasks, brief (L4 fixed), updates, this file, README, CLAUDE.md, CHANGES_LOG |
| 8 | Risk register | pass-with-followup | Medium / Low items in TODO.md; old prefs without `role` load (`tests/test_prefs.py::test_old_prefs_file_without_role_still_loads`); watcher poll unchanged |
| 9 | Security | pass (after H1) | See below |

**§5 Test inventory (spec-001 files):** unit and fake-agent tests 143 (`test_app` 19, `test_agent_session` 14, `test_permissions` 11, `test_readers` 10, `test_transcripts` 10, `test_documents` 9, `test_layout` 8, `test_chat_app` 8, `test_claude_cli` 8, `test_prefs` 7, `test_actions` 7, `test_config` 6, `test_watcher` 6, `test_telegram` 6, `test_projects` 5, `test_channels` 4, `test_server` 3 real uvicorn, `test_generic` 1); browser end-to-end 16 (`test_desk_e2e` 9, `test_layout_e2e` 5, `test_sessions_e2e` 1, `test_actions_e2e` 1); real agent: Stage 1 checks (updates.md 2026-11-28), W4 resume, and the W7 checks on a sim-bench copy. Fakes: the SDK client and the Bot API are faked so the suite runs offline and free; the real runs cover them, except the Telegram tap (M3).

**§5 Failure-mode walk-through:**

| Failure the spec must prevent | Test that fails if it comes back |
|---|---|
| Another web page or PC drives the desk | `tests/test_app.py::test_rejects_non_local_client`, `::test_foreign_origin_rejected`, `::test_ws_without_token_rejected`; `tests/test_server.py` |
| `bypassPermissions` from config or prefs | `tests/test_permissions.py::test_bypass_mode_refused`; `tests/test_agent_session.py::test_bypass_mode_refused_by_session` |
| git push without asking | `tests/test_permissions.py::test_git_push_asks_even_if_allowed` |
| An Ask turn edits a file | `tests/test_permissions.py::test_ask_turn_denies_writes_without_asking`, `tests/test_chat_app.py::test_ask_turn_cannot_edit_but_edit_turn_can` |
| Stopped turn's output leaks into the next | `tests/test_agent_session.py::test_interrupt_drains_old_output` |
| API key used instead of the subscription | `tests/test_agent_session.py::test_api_key_removed_from_env` |
| Bot token in logs | `tests/test_telegram.py::test_token_never_in_logs` |
| The page changes prefs other than layout / role / pinned | `tests/test_layout.py::test_put_prefs_cannot_change_other_prefs` |
| Paths outside the project | `tests/test_documents.py`, `tests/test_readers.py` (`safe_path`) |
| Project names in the package | `tests/test_generic.py::test_no_project_names_in_package` |

**§9 Security:**
- **127.0.0.1, Host, Origin, token:** `routes/guard.py`, tests above; documents in a sandboxed frame with an opaque origin (`DOC_SANDBOX`).
- **No `bypassPermissions`:** refused at prefs load and session start; the page can't set `permission_mode` (`PrefsUpdate`).
- **Secrets:** token and chat id only in `~/.product_desk/prefs.json`; `page_prefs` never sends the channel; H1 fixed.
- **Subprocesses:** the render command runs with `shell=False` and an argument list, after a one-time OK per project.
- **Paths:** `safe_path` + no hidden folders (`documents.py`).
- **Telegram:** messages carry tool, target and counts only; other chats ignored (`tests/test_telegram.py::test_other_chat_ignored`).

**Definition of done vs. state:** every requirement is ● except R9 (◐: the owner's phone tap, M3). The owner's instruction for this close-out (2026-12-18) is "if no High remains, set Implemented", so the spec is marked Implemented with R9's tap recorded as the one open item. The Stage 1 gate (a week of real use) is a roadmap gate, not a requirement of this spec, and is still open.

**Follow-up tickets:** M3, M4, M5, L1, L2, L3 → `TODO.md`.

## Part 4: Persona views

Not run for this review, to keep real spend low; the architect's earlier view on §3a is in spec-002's updates.md (2026-12-18, verdict Concerns, about $0.10). Ask the personas from the desk on this file if you want their view before relying on it.
