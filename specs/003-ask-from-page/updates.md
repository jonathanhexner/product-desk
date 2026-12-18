# spec-003 — Progress & verification updates

Newest first.

## 2026-12-18 — Synced with Stage 2 and spec-002; L1 L3 L4 L5 fixed

Owner (2026-12-18): "sync it with the latest activities" before his own try. Status stays **Code Review** until then.

What changed:
- **Two bridges in one frame.** The feedback buttons (spec-002) are added next to the Ask picker. In Ask mode a
  click on a feedback button used to be swallowed by the picker; now it opens the feedback note and picking still
  works. A picked block's text left the buttons in ("... Like Dislike Question"); now the desk's own elements are
  left out.
- **L5:** an Ask turn can't change files: `PermissionBroker` denies Edit / Write / MultiEdit / NotebookEdit without
  asking, as `can_use_tool` and as a PreToolUse hook (so a project rule or `acceptEdits` can't let it through).
  Bash still asks as usual. Edit turns are unchanged.
- **L3:** a markdown page whose picker didn't load shows no Ask toggle and says why; if an HTML frame never answers
  after Ask is turned on, the bar says so.
- **L4:** headings in markdown shown in the page get ids (the same slug the feedback buttons use), so Ask prompts and
  feedback name the same `#anchor`.
- **L1:** routes moved from `app.py` into `product_desk/routes/` (`ask_prompt` and the socket in `routes/chat.py`,
  `raw_document` in `routes/documents.py`).
- Checked with the rest: sessions picker (the About chip is cleared on project switch, kept across a session
  switch), the chat open / close panel (a pick opens it), persona asks from a picked element (real check in
  spec-002 updates).

### How it was verified

| Claim | Evidence |
|---|---|
| Feedback buttons work in Ask mode; picking still works | `tests/e2e/test_ask_e2e.py::test_feedback_buttons_work_in_ask_mode`; real: on a sim-bench copy, Question opened the note, the chip stayed empty |
| Picked text leaves out the desk's buttons | `tests/e2e/test_ask_e2e.py::test_picked_text_leaves_out_desk_buttons` |
| L5 Ask turn can't edit; the next Edit turn asks | `tests/test_permissions.py::test_ask_turn_denies_writes_without_asking`, `tests/test_chat_app.py::test_ask_turn_cannot_edit_but_edit_turn_can`, `tests/test_agent_session.py::test_options_use_project` (hook registered) |
| L3 missing picker | `tests/e2e/test_ask_e2e.py::test_missing_picker_says_so` |
| L4 heading anchors | `tests/e2e/test_ask_e2e.py::test_markdown_headings_have_anchors`; real: picked heading carried `#3-goal` |
| Real Ask turn | real: a heading of a sim-bench spec (HTML) picked, Ask: correct one-sentence answer, no approval asked, ~$0.17 |
| L1 behaviour unchanged | every existing test unchanged and green |
| Full suite | 284 passed (39 in Chromium), 2026-12-18 |
| Not done | the owner's own try; L2 and L6 wait for a week of use |

## 2026-12-04 — Approved, built, reviewed (Code Review)

**Status:** Code Review. The owner approved the spec on 2026-12-04 ("approve spec-003, build it"). T1-T5 are done and T6 is partly done: the real agent checks below ran, and the owner's own try is still open. 140 tests pass, 22 of them new. REVIEW.md has 0 High findings. Nothing is committed.

### How it was verified

| Claim | Evidence |
|---|---|
| Full suite green on Windows | `.venv/Scripts/python -m pytest -q` → 140 passed (2026-12-04) |
| R1 R2 R3 R5 in a real browser | `tests/e2e/test_ask_e2e.py`: 9 tests in Chromium (off leaves clicks alone, Esc, click picks and doesn't follow, Enter picks, section and diagram box named, markdown pickable, forged picks ignored, a pick doesn't send, Edit → Approve → refresh) |
| R4 file on disk unchanged, bytes kept | `tests/test_ask.py::test_file_on_disk_unchanged` (non-UTF-8 byte included); real check 5: `deskAsk` not in the edited file |
| R6 R7 R8 prompt and source `.md` chosen by the server | `tests/test_ask.py` (9 tests); `tests/test_chat_app.py::test_ask_message_starts_turn` (a `source` sent by the page is ignored) |
| Real 1: Ask on sim-bench (the real repo, read only) | spec-104 markdown, heading "1. Problem": correct one-sentence answer, \$0.37 (estimate) |
| Real 2: Ask on product-desk (the real repo, read only) | spec-003 markdown, mermaid box "T3-T4": correct answer naming desk.js, app.py, build_prompt, \$0.16 |
| Real 3: Ask on the roadmap page | copy of `docs/roadmap.html` with the picker added on serving, title heading: correct summary, \$0.23 |
| Real 4: Edit on a rendered sim-bench spec | scratch copy of sim-bench spec 117 (md2html HTML). Prompt named `spec.md`, not the HTML. Denied: file unchanged (\$0.17). Approved: `spec.md` changed, render ran after the first-time OK, page refreshed with the new heading (\$0.07) |
| Real 5: Edit on hand-written HTML | scratch copy of `docs/roadmap.html`: edit approved, file changed, page refreshed, Ask mode still on, \$0.17 |
| No page errors in the real runs | Playwright `pageerror` list empty in every run |
| Spec lints | `prd_lint.lint(spec, root=D:/product-desk)`: 0 errors, 0 warnings |

Found by the real checks and fixed:
- On markdown pages the section anchor came out as "#out" (the page's wrapper element); now only a heading's own id is used.
- Diagram labels split over line breaks ran together ("Editstatic/..."); the parts now keep a space.

Fixed from the review (REVIEW.md Part 2 and Part 4):
- Long paths were cut at 120 characters.
- `AskTarget` now rejects unknown fields; `kind` comes from a fixed list; quote marks are removed from headings and labels.
- The error handling for `ask` is limited to the `ask` message.
- The chip shows the full text the agent gets.
- Enter picks the focused element.
- The chip is announced to screen readers; "type first" is shown as visible text.
- Send is a plain button while a target is picked.
- Dark-mode contrast on the main buttons; 44 px buttons on phones.

**Open:** the owner's own Ask and Edit on a real repo (R7, R9). Follow-ups are in `TODO.md`.

## 2026-12-04 — Drafted

**Status:** Draft (no code). Written from the owner's asks of 2026-12-04: "make it interactive for any element, allow clicking to ask questions, and potentially edit" and "build a quick prototype that we can try out on our projects". The owner agreed to write the spec first ("do you want to first finish what's required? I think it should be pretty simple").

### How it was verified

| Claim | Evidence |
|---|---|
| Documents already load in a sandboxed frame the desk serves | `product_desk/static/desk.js` `frame()` (`sandbox allow-scripts allow-popups`); `product_desk/app.py` `raw_document` (read 2026-12-04) |
| Chat already takes prompts over the project socket | `product_desk/app.py` `handle` (`prompt`, `approve`, `deny`, `stop`, `retry`) |
| Spec lints against this repo | `prd_lint.lint(spec, root=D:/product-desk)`: 0 errors, 0 warnings |
| Brief renders | Chromium, `brief.html#all`: no page errors |
