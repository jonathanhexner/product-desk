# TODO

Small follow-ups and housekeeping. Bigger work gets a spec (see ROADMAP.md).

- [x] spec-003 L1: `product_desk/app.py` is over 300 lines; move the routes into a `routes/` package (done 2026-12-18: `product_desk/routes/`).
- [ ] spec-003 L2: decide after a week of use whether Ask mode should turn off when switching documents or projects.
- [x] spec-003 L3: if `/static/ask_bridge.js` fails to load, say so in the document bar instead of leaving a toggle that does nothing (done 2026-12-18).
- [x] spec-003 L4: markdown shown in the page has no heading ids, so Ask prompts name the heading but no `#anchor` (done 2026-12-18).
- [x] spec-003 L5: enforce "no edits" in Ask turns (deny Edit / Write in `PermissionBroker` during an `ask` turn), not only ask for it in the prompt (done 2026-12-18).
- [ ] spec-003 L6: phones have no hover; decide after use whether Ask mode is hidden below 700 px.
- [ ] spec-001 M3 (owner): tap Approve on one Telegram approval to close R9's real check.
- [ ] spec-001 M4: git guard: also force "ask" for `git checkout -- <path>`, `git restore`, `git clean -f`, `git stash drop` (they lose work).
- [ ] spec-001 M5: give the WebSocket messages (prompt, approve, deny, stop, retry) a pydantic model with `extra="forbid"` and a plain error.
- [ ] spec-001 L1: `static/desk.js` is 351 lines; split the chat pane from the document pane.
- [ ] spec-001 L2: update the switcher's "N waiting" badge live (on approval events from other projects), not only on page load.
- [ ] spec-001 L3: refresh the action buttons when desk.yaml changes (today: on page load or project switch).
- [ ] spec-002: run `/code-review` on spec-002 → its REVIEW.md; read Part 4 persona views into the findings table (R10).
- [ ] Owner 2026-12-26 (product requirement, the heart of the desk): a decision card must carry guiding information (guide link, views: flow/classes/mock, shots on a sample trip, what-to-look-for steps, real numbers, recommended option). The desk should flag or hold back a decision whose status JSON has no guide link and no views/shots, and the feature page should show the guide's diagrams and shots right next to the card. Probably part of spec-009 (views/shots) or a new spec. See CLAUDE.md "Every decision comes with a guide".
- [ ] Owner 2026-12-26: build the decision-guide checklist in docs/DECISION_GUIDES.md into the desk: two maps (journey + progress) at the top of a guide, an approve-means/doesn't-mean box, one open-asks list with states, the three pre-owner checks (persona reader, code accuracy, phone/dark layout), and notify-on-change instead of polling.
