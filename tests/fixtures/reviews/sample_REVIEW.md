# spec-042 — Code review

**Status:** Blocked, 2 High findings · **Date:** 2026-10-31 · **Base:** `main` · **Checklist:** `docs/CODE_REVIEW_CHECKLIST.md`

Made-up review in the shape real ones take (mixed table layouts, bold finding text), for parser tests.

## Part 2: Findings

### High

| # | Finding | Evidence | Status |
|---|---|---|---|
| H1 | **The export path has no real-data proof.** Checklist: "a new public API with no E2E test exercising it on real data". Only a fake storage backend was used | updates.md 2026-10-31; R5 R6 R9 | Open: needs a real run |
| H2 | **R13 fails its check.** Thumbnails at 512 px differ from full size beyond the agreed tolerance | `reports/r13/`; ISSUE-7 | Open: owner decision |

### Medium

| # | Finding | Ticket |
|---|---|---|
| M1 | The worker must stay online for a whole export; a drop loses the job | ISSUE-8 |
| M2 | A queued export reads "Running" | ISSUE-9 |
| M3 | Behaviour changes to confirm: files in subfolders are skipped; a failed metric write now fails the run | spec notes |
| M4 | Default settings changed, so baselines may shift. Not measured | TODO |

### Low

| # | Finding | Ticket |
|---|---|---|
| L1 | `ItemService.bulk_create` is now used by tests only | TODO |
| L2 | `store.py` is 320 lines | TODO |
| L3 | `create` has 6 parameters (was 5) | Accepted: mirrors the request |
| L4 | Old rows stuck at `running` with no job to end them | TODO |
| L5 | Report files for R13 not written | updates.md |

## Part 3: Verdict per area

| § | Area | Verdict | Note |
|---|---|---|---|
| 5 | Testability | **fail** | H1 |
| 8 | Risk register | **fail** | H2, M1 |
