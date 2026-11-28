# product-desk — Roadmap

The one roadmap for this repo. Every spec gets a row in the Specs table; stage and decision changes are recorded here.

## Stages

| Stage | What | Gate | Status (2026-11-27) |
|---|---|---|---|
| 1 — Thin desk | spec-001 W1-W3: server, config, readers, project switcher; document pane + watcher; chat with approvals and stop | the owner uses it for a week on a real project | In progress: W1-W2 done 2026-11-28; W3 next (needs the sign-in answer) |
| 2 — Full desk | spec-001 W4-W7: sessions, actions, layouts and roles, second project, close-out | two projects work with only a `desk.yaml` each; REVIEW.md with no High finding | Not started |

## Specs

| Spec | Title | Stage | Status | Progress & evidence |
|---|---|---|---|---|
| [001](specs/001-desk-core/spec.html) | Desk core: product development for any project from a local web page (navigator, documents, chat with the Claude Code agent via the Agent SDK, approvals; later sessions, actions, layouts, roles) | 1, then 2 | In Progress (approved 2026-11-28); W1-W2 done, 65 tests green | [brief](specs/001-desk-core/brief.html) · [tasks](specs/001-desk-core/tasks.html) · [updates](specs/001-desk-core/updates.html) |
| [002](specs/002-personas-feedback-review/spec.html) | Personas, feedback and code review: ask a role (CEO, eng lead, architect, app or product designer) for an opinion; Like / Dislike / Question on any section into feedback.md; Code review action with sim-bench's standard | 2 | Draft 2026-11-28, awaiting owner approval; brief not written | [tasks](specs/002-personas-feedback-review/tasks.html) · [updates](specs/002-personas-feedback-review/updates.html) |

## Decisions

- 2026-11-27: generic tool in its own repo (`product-desk`), split out of sim-bench spec-121. sim-bench adopts it later with one `.desk/desk.yaml`.
- 2026-11-27: local only, no GitHub remote until the owner says (public or private still open).

## Open questions

Sign-in and billing for desk turns; whether the CEO role hides the chat; the second test project; default actions; public vs private repo. Tracked in [spec-001](specs/001-desk-core/spec.md).
