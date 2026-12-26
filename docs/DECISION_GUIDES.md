# Decision guides: what the owner needs to decide

Collected 2026-12-26 from two projects' approval rounds. Each item comes from a real moment where the owner couldn't decide. The short rule is in `CLAUDE.md` ("Every decision comes with a guide"); this page is the checklist behind it, and the spec for the desk to enforce it (see `TODO.md`).

## What every guide contains

1. **Two maps first.** The user journey with the affected step highlighted, and build progress (● done, ◐ in progress, ○ not started) with "you are here".
2. **Exactly what's being approved,** highlighted on a drawing or screenshot of where users see it. Everything else on the drawing is marked "context only".
3. **"Approve means / doesn't mean" box:** what it fixes, what it unlocks, whether it can be reversed and how quickly, what it costs, and what it does *not* approve (for example, the screen design).
4. **How it works:** a flowchart of what changes, plus the data or class diagram.
5. **Evidence:** the real numbers, and before/after screenshots or a mock on a sample trip or fixture.
6. **What to look for in the app,** as numbered steps.
7. **Options with consequences and one recommendation.** Ideas the owner raised get options A/B/C with trade-offs on the same guide, never a bare-text question.
8. **Hidden judgment calls are flagged** as explicit questions, each with a suggested alternative (for example, a message that gives the wrong advice when the server fails).

## Writing rules

- No internal IDs (card numbers, task codes, decision numbers) unless explained in a clause. File paths go only in a "For the developer" footer.
- One answer place per question, linked from the guide. Separate questions are visibly separate.
- Before asking, read the answers file. If the owner already answered, report what was done instead.

## Three checks before the owner sees a guide

1. An owner-persona reader: can someone who didn't build it decide from this page alone?
2. An accuracy check against the code: every claim on the mock matches what the code does.
3. A layout check: phone width and dark mode.

## Keeping track

- One list of open asks with their state; the daily report points at it, and no ask lives only in email or chat.
- Notify on change; don't poll on a timer.
