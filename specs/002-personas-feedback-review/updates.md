# spec-002 — Progress & verification updates

Newest first.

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
