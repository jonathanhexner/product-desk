# spec-003 — Code review

**Status:** Passed (0 High findings) · **Date:** 2026-12-04 · **Base:** `spec/001-w1` HEAD `6c39505` + uncommitted spec-003 changes · **Checklist:** `docs/CODE_REVIEW_CHECKLIST.md` · **Reviewer:** self-review (the agent that built it), plus persona views in Part 4.

Tests run now: `.venv/Scripts/python -m pytest -q` → **140 passed** (after the Part 4 fixes) (Windows, Chromium for `tests/e2e`).

## Part 1: How it works

| Module | Role |
|---|---|
| `product_desk/ask.py` (new, ~100 lines) | `AskTarget` (page input, cleaned and capped, `extra="forbid"`, `kind` from a fixed list), `inject_bridge`, `bridge_script`, `build_prompt` |
| `product_desk/static/ask_bridge.js` (new, 95 lines) | Runs inside the sandboxed document frame: outline on hover, pick on click (capture phase), `describe`, posts `pick` / `esc` / `ready` to the parent; obeys `mode` only from the parent |
| `product_desk/app.py` (changed) | `raw_document` adds the picker to served HTML (bytes kept with `surrogateescape`); `ask_prompt` checks the target, resolves the file inside the project, fills `source`; socket message `ask` |
| `product_desk/static/desk.js`, `index.html` (changed) | Ask toggle on the document bar, Esc, frame-source check, About chip, Ask / Edit buttons; picker inlined into markdown pages |

Dependency direction: `app.py` → `ask.py` → pydantic only. `ask.py` imports nothing from the desk. Nothing imports `app.py`.

Data flow: frame `pick` (postMessage) → desk page checks `ev.source` → chip → owner presses Ask / Edit → WebSocket `ask` {mode, words, target} → `ask_prompt` (validate, resolve, source `.md`) → `build_prompt` → `AgentSession.send` → the usual approvals → FileWatcher → page refresh.

## Part 2: Findings

### High
None.

### Medium
None open. Three found during this review and fixed before writing it (tests added):
- `AskTarget.file` was capped at 120 characters, so a deep path would fail to resolve → `MAX_PATH = 500` (`tests/test_ask.py::test_target_rejects_unknown_fields_and_keeps_long_paths`).
- `AskTarget` ignored unknown fields → `extra="forbid"` (same test).
- The `ask` error handling first wrapped every socket message; a `ValueError` from any message would have been reported as "Ask: …" → narrowed to the `ask` branch (`product_desk/app.py` `handle`).

### Low (follow-up, TODO.md)
- **L1** `product_desk/app.py` is 424 lines (>300). It was 394 before this spec; the routes could move to a `routes/` package. Already over before spec-003. · **Status:** Fixed 2026-12-18: routes moved to product_desk/routes/ (guard, hub, projects, documents, chat); app.py 134 lines
- **L2** Ask mode stays on when the owner switches documents or projects (`desk.js:9` `askOn` is page-wide). This is deliberate so a refresh after Edit keeps it on, but it may surprise. Decide after a week of use.
- **L3** If `/static/ask_bridge.js` fails to load, markdown pages show the Ask toggle but picking does nothing, with no message (`desk.js:10`). · **Status:** Fixed 2026-12-18: no toggle on a markdown page without the picker; the bar says why, also when an HTML frame never answers
- **L4** Markdown rendered in the page (marked) has no heading ids, so prompts about markdown documents carry no `#anchor`; the heading text is still named. · **Status:** Fixed 2026-12-18: markdown headings get ids (the feedback buttons' slug)
- **L5** (architect) "Don't change any files" in an Ask turn is asked for in the prompt, not enforced; an edit attempt still needs Approve. Possible fix: deny Edit / Write during an `ask` turn in `PermissionBroker`. · **Status:** Fixed 2026-12-18: PermissionBroker denies Edit / Write / MultiEdit / NotebookEdit in Ask turns (can_use_tool and a PreToolUse hook)
- **L6** (app designer) A phone has no hover, so the first tap picks without the hover outline; the dashed outline and the chip show what was picked. Decide after use whether Ask mode is hidden below 700 px.

## Part 3: Verdict per area

| § | Area | Verdict | Notes |
|---|---|---|---|
| 1 | Structure | pass-with-followup | New modules are small and single-purpose; L1 (app.py size, pre-existing) |
| 2 | Code quality | pass | try/except only around page input; no prints; ASCII CLI output unchanged |
| 3 | Naming, packages | pass | Full imports; `ask.py` / `ask_bridge.js` named after the feature |
| 4 | Layering | pass | No reverse imports; nothing project-specific (`tests/test_generic.py` covers the new files) |
| 5 | Testability | pass | Inventory below; real agent on real documents (updates.md) |
| 6 | Boundary contracts | pass | `ask` message validated by `AskTarget` (`extra="forbid"`), file resolved inside the project, plain "Ask: …" errors, no stack traces |
| 7 | Documentation | pass | spec, tasks, brief, updates, REVIEW, CHANGES_LOG, ROADMAP updated |
| 8 | Risk register | pass-with-followup | L2-L4 in TODO.md; hot path: one small file read per HTML document served (not on the watcher loop) |
| 9 | Security | pass | See below |

**§5 Test inventory:** unit 9 (`tests/test_ask.py`), fake-agent over a real socket 2 (`test_ask.py::test_ask_message_server_fills_source`, `test_chat_app.py::test_ask_message_starts_turn`), browser end-to-end 9 (`tests/e2e/test_ask_e2e.py`, including Edit → Approve → refresh), real agent 5 checks (updates.md). Fakes: the agent is faked in the automated tests so they run offline and free; the real-agent runs cover it.

**§5 Failure-mode walk-through:**

| Failure the feature must prevent | Test that fails if it comes back |
|---|---|
| Ask mode breaks normal clicks in briefs (tabs, links) | `test_off_leaves_clicks_alone`, `test_esc_leaves_ask_mode` |
| A pick follows a link or presses a button | `test_click_picks_not_follows` |
| Another window forges a pick | `test_message_from_other_window_ignored` |
| A pick sends a turn by itself | `test_pick_does_not_send` |
| An Edit skips Approve or the page doesn't refresh | `test_edit_goes_through_approve` |
| A forged `kind` or heading shapes the prompt | `test_ask.py::test_forged_kind_and_quotes_cannot_shape_the_prompt` |
| The page chooses which file the agent edits | `test_chat_app.py::test_ask_message_starts_turn` (a page-sent `source` is ignored) |
| A path outside the project | `test_ask.py::test_ask_message_server_fills_source` |
| Document text read as instructions / too long | `test_target_text_is_quoted_and_capped` |
| Served file changed on disk, or bytes mangled | `test_file_on_disk_unchanged` |

**§9 Security:**
- **127.0.0.1, Host, Origin and token:** unchanged; `ask` arrives only on the token-checked socket.
- **Sandbox:** documents stay in the sandboxed frame (`allow-scripts allow-popups`, no `allow-same-origin`). The picker runs with the document's opaque origin, never the desk's.
- **Forged picks:** a document's own script can post a pick (accepted risk, spec risk 1). It only fills the chip, which the owner reads before pressing, and the text is quoted as content.
- **No `bypassPermissions`:** edits go through approvals; the real check showed a denied Edit leaving the file unchanged.
- **Paths:** `ask_prompt` resolves through `DocumentService.resolve` (rejects `..`, hidden folders).
- **No new subprocess or secret.**

**Follow-up tickets:** L1-L6 → `TODO.md`.

## Part 4: Persona views

Each persona read the spec, REVIEW.md and the code (read-only) on 2026-12-04. Their points were then fixed the same day, except those marked open.

**Architect: Concerns.**
- Likes: the server, not the page, picks the file to edit; the trust layers are right (sandbox, frame-source check, the picker obeys only its parent, unknown fields rejected, a pick never sends).
- Concerns:
  - *`kind`, heading and label reach the unquoted prompt line, and a `"` in a heading could close the quotes:* fixed (`kind` from a fixed list, `"` replaced; `test_forged_kind_and_quotes_cannot_shape_the_prompt`);
  - *the chip cut the quote at 140 characters while 200 reach the agent:* fixed (shows all of it);
  - *the spec's diagram and tables missed `ask_prompt`, `bridge_script` and the limits:* fixed.
- Questions: enforce "no edits" in Ask turns → L5, open. Does the chip clear on project switch? Yes, it already did (`setTarget(null)` on switch).

**Head of SW engineering: Concerns.**
- Likes: every risky case has a browser test that fails if it breaks; the server chooses the file; the estimate held (about a day, built in one session; the real checks cost about $1.17).
- Concerns:
  - *the docs still said Draft:* fixed (spec, tasks, updates, ROADMAP);
  - *no automated test for Edit:* fixed (`test_edit_goes_through_approve`);
  - *R9 had no product-desk Edit:* fixed (real check 5, on a copy of `docs/roadmap.html`).
- Question: should Ask mode turn off on document switch? → L2, open; the bar now reads "Ask mode on … (Esc leaves)".

**App designer: Concerns.**
- Likes: a real toggle with `aria-pressed` plus a text note; the solid and dashed outlines differ by line style, not only colour; focus goes to the chat box after a pick.
- Concerns, all fixed:
  - *picking needs a pointer:* Enter on a focused element now picks (`test_enter_picks_focused_element`), and the chip is `aria-live`;
  - *Ask and Send were both main buttons:* Send is plain while a target is picked, and Edit comes last;
  - *dark-mode contrast:* dark text on the light blue;
  - *touch targets:* 44 px below 700 px wide;
  - *"type first" was placeholder text only:* it now shows in a visible status line.
- Question: phones (no hover) → L6, open.
