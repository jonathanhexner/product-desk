# spec-003 — Tasks

**Spec:** [spec.md](spec.html) · **Status:** Code Review 2026-12-04 (approved and built the same day); synced 2026-12-18 · **Depends on:** spec-001 W3

Rough size (estimate, not measured): about 1 day.

## Design notes
- **D1:** the picker runs inside the sandboxed frame and talks to the desk only by `postMessage`; the desk checks `event.source` is the frame it shows.
- **D2:** Ask mode intercepts clicks in the capture phase, so the document's own handlers don't run while it is on.
- **D3:** the server builds the prompt from the target (`ask.py`); the page sends only target, mode and the owner's words.

## W1 — Ask and edit from the page (~1 day)
- [x] T1 `product_desk/static/ask_bridge.js`: `setMode`, hover outline, click pick, `describe` (nearest heading, kind, text, diagram box label) — R2 R3
- [x] T2 `product_desk/ask.py`: `AskTarget`, `inject_bridge`; `raw_document` adds the picker to HTML; `markdownPage` adds it to markdown — R4
- [x] T3 `static/desk.js` + `index.html`: Ask toggle on the document bar, Esc, frame message check, About chip with Ask / Edit — R1 R5
- [x] T4 `ask.py` `build_prompt` (quoted, capped; `.md` source for edits); socket message `ask` in `app.py` — R6 R7 R8
- [x] T5 Tests `tests/test_ask.py`, `tests/test_chat_app.py` (ask message), `tests/e2e/test_ask_e2e.py` — R1-R8
- [~] T6 Real check: Asks on sim-bench and product-desk documents and an Edit + refresh on a scratch copy done; REVIEW.md written. Owner's own try on the real repos still open — R7 R9
- [x] T7 (2026-12-18) Sync with Stage 2 + spec-002: feedback buttons work in Ask mode, picked text leaves out the desk's buttons; L1 L3 L4 L5 fixed; real Ask turn on a sim-bench copy — R4 R6 R9
