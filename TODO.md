# TODO

Small follow-ups and housekeeping. Bigger work gets a spec (see ROADMAP.md).

- [ ] spec-003 L1: `product_desk/app.py` is over 300 lines; move the routes into a `routes/` package (REVIEW.md, spec-003).
- [ ] spec-003 L2: decide after a week of use whether Ask mode should turn off when switching documents or projects.
- [ ] spec-003 L3: if `/static/ask_bridge.js` fails to load, say so in the document bar instead of leaving a toggle that does nothing.
- [ ] spec-003 L4: markdown shown in the page has no heading ids, so Ask prompts name the heading but no `#anchor`.
- [ ] spec-003 L5: enforce "no edits" in Ask turns (deny Edit / Write in `PermissionBroker` during an `ask` turn), not only ask for it in the prompt.
- [ ] spec-003 L6: phones have no hover; decide after use whether Ask mode is hidden below 700 px.
