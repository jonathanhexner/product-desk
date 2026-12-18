# spec-002 — Progress & verification updates

Newest first.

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

### How it was verified

| Claim | Evidence |
|---|---|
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
