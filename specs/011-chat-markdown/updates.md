# spec-011 updates

## 2026-12-28: built and verified

Owner: "fix the markdown in chat replies too". A small built-in formatter in desk.js, DOM nodes only. First run hung
the page: bold called the formatter again and both shared one global regex position; each call now has its own copy.
Lists first showed spread across the row (the navigator's `li` flex style); chat lists now override it.

### How it was verified

| Claim | Evidence |
|---|---|
| Headings, bold, italic, code, lists (nested), quotes, code blocks, tables, links formatted at 390 px, streamed in 7-character pieces | `tests/e2e/test_desk_e2e.py::test_reply_markdown_is_formatted_and_safe` |
| HTML and `javascript:` links stay text; nothing runs | same test (`window.pwned` unset, no `img`, no `javascript:` href) |
| No side scroll; table stays on screen | same test |
| Earlier chat, sessions and Ask tests unchanged | `test_chat_stream_and_approval`, `test_stop_button`, `tests/e2e/test_sessions_e2e.py`, `tests/e2e/test_ask_e2e.py` |
| Whole suite | 397 passed |
