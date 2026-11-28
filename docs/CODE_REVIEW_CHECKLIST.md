# Code Review Checklist

Generic checklist applied to every spec before its status moves from `Code Review` to `Implemented`. Per-spec findings go in that spec's own `REVIEW.md`.
Adapted from sim-bench's `docs/guides/CODE_REVIEW_CHECKLIST.md` (2026-11-28).

**Invoke via**: `/code-review` (see `.claude/commands/code-review.md`).
**Gate**: CLAUDE.md status rules: no spec is `Implemented` without a REVIEW.md that has no unwaived `fail`.

---

## How to use this document

For each criterion, the reviewer (agent or human) records one of:

- `pass`: criterion met
- `pass-with-followup`: minor finding; ticket filed; merge OK
- `fail`: High-severity finding; **blocks handoff** until resolved or explicitly waived by the owner (waiver recorded in REVIEW.md)

Mark a criterion `n/a` with one line of reason when it cannot apply (e.g. no database).

**High-severity findings (any of these) BLOCK handoff:**

- A test that passed before now fails
- A safety mechanism removed without a replacement
- A contract claimed but not enforced at runtime (the test inspects source, not behaviour)
- A new public API or page flow with no end-to-end test on realistic data
- A stored-data format change without a migration story for existing data
- A dependency added without a Windows + `.venv` install check
- Any §9 security criterion marked `fail`

---

## 1 · Structure

- [ ] **No module >300 LOC** unless it has one named responsibility and a comment at the top justifying the size.
- [ ] **No module mixes responsibilities**: schema + write path + validation in one file is a smell.
- [ ] **No file holds several unrelated classes** unless they form a closed type family (e.g. a dataclass and its enum).
- [ ] **One purpose per module**: if its docstring can't say it in one sentence, split it.
- [ ] **No function with >4 parameters** without a reason; otherwise group them into a typed request object.
- [ ] **No dead code**: unused imports, unused private functions, impossible branches, orphan files in the repo root.
- [ ] **Dependency direction respected**: record the intended layering; check with grep that no new module crosses it.

## 2 · Code quality

- [ ] **Try/except** only around operations that can really fail (I/O, parsing, external APIs, subprocesses). Bare `except:` is a fail. Swallowing an exception to a warning on a load-bearing path is a fail.
- [ ] **If/else nesting** ≤ 3 levels; deeper means split the function.
- [ ] **No silent defaults at boundaries**: `config.get(key, default)` only for truly optional values.
- [ ] **No precedence-dependent expressions** without parentheses (e.g. `a or b if cond else c`).
- [ ] **Comments answer "why", not "what"**.
- [ ] **Logging, not prints**; CLI output ASCII-only (CLAUDE.md).

## 3 · Naming and package structure

- [ ] **Module names match contents**; rename or split when a module grows unrelated helpers.
- [ ] **Naming consistent** within a sibling group.
- [ ] **Subpackage when ≥3 files share a concern**.
- [ ] **`__all__` declared** for any new public-surface module, or the project convention documented.
- [ ] **Full imports, no relative imports** (CLAUDE.md).

## 4 · Layering and coupling

- [ ] **No reverse imports** (low-level module importing high-level, e.g. a helper importing `app.py`).
- [ ] **Framework at the edge**: FastAPI and other framework imports stay in the routes module; helpers test without them.
- [ ] **No duplicated logic**: search for an existing helper before writing a new one.
- [ ] **Single writer per piece of state** (prefs file, transcript, pending approvals): if two paths write it, one is wrong.
- [ ] **Two-way writers documented**: if two paths *must* write the same place, name the contract that keeps them from conflicting.
- [ ] **Nothing project-specific in the package**; it belongs in the project's `.desk/desk.yaml`.

## 5 · Testability: the load-bearing section

- [ ] **Test inventory recorded** in REVIEW.md: count of tests per kind (static / unit / fake-backed / end-to-end).
- [ ] **At least one real end-to-end test** exercises the feature on realistic data (a real project folder, a real browser, or the real agent where the spec says "real:"). "Static + unit only" is a fail for any feature on the main user path.
- [ ] **One responsibility per test**: the assertion is named clearly; no test mixes three unrelated checks.
- [ ] **Each mock or fake justified**: why can't this run against real code?
- [ ] **Failure-mode walk-through**: for each failure the feature was meant to prevent, name the test that would fail if it came back. No such test → file a ticket.
- [ ] **Tests run on Windows** with `.venv/Scripts/python -m pytest`.

## 6 · Boundary contracts

- [ ] **Each new boundary** (config file, prefs file, HTTP / WebSocket message, external API response) has an enforcement mechanism, not just documentation.
- [ ] **`extra="forbid"`** on every new Pydantic model that represents an external contract.
- [ ] **Contract claimed but not invoked = fail**: a schema that is defined but never used to validate is dead code.
- [ ] **Errors at a boundary are plain**: name the file / field and the fix; no stack traces reach the page.
- [ ] **Config knob → producer check**: for every config field that gates behaviour downstream, the step that produces the gated value exists.
- [ ] *If applicable*: dataframe or database schemas declare required columns non-nullable and enumerable domains checked.

## 7 · Documentation deliverables

A feature isn't reviewable without these. Check each in the spec dir:

- [ ] **`spec.md`**: the PRD in the CLAUDE.md format (incl. 3a Architecture and 4a Code sketches), status current.
- [ ] **`tasks.md`**: design notes + task list, boxes ticked to match the code.
- [ ] **`brief.html`**: agrees with spec.md.
- [ ] **`updates.md`**: dated entry with a "How it was verified" table.
- [ ] **`REVIEW.md`**: this checklist's output.
- [ ] **README.md / CLAUDE.md** updated if commands, entry points or rules changed.
- [ ] **CHANGES_LOG.md** has an entry per change.
- [ ] *If applicable*: architecture docs updated when classes, data flow or stored formats changed.

**Drift between code and docs is itself a finding.** If the docs are wrong, fix them.

## 8 · Risk register

- [ ] **Known deferred work**: each `pass-with-followup` has a filed ticket (new spec or `TODO.md` line).
- [ ] **Workarounds named and tested**: a temporary pin or hack has a test that fails if someone "fixes" it before lifting the reason for it.
- [ ] **Backwards compatibility**: list what breaks for existing prefs, transcripts or configs; fix or document.
- [ ] **Hot-path cost**: if a hot path (watcher poll, event stream) now does more work, measure it on a representative input.

## 9 · Security of a local web tool

- [ ] **Bind 127.0.0.1 only**; requests from any other address are refused.
- [ ] **Origin and Host checked** on every HTTP request and WebSocket handshake, so other web pages open in the owner's browser cannot drive the desk (plus a per-launch token where the spec asks for one).
- [ ] **No `bypassPermissions`**: refused at config load and at session start; approvals cannot be skipped by config, prefs or a request.
- [ ] **Secrets never in a repo**: tokens and keys live in `~/.product_desk/` or the environment; never in `desk.yaml`, logs, transcripts or the page.
- [ ] **Subprocesses run without a shell** (`shell=False`, argument list), with paths quoted by the library, not by string building.
- [ ] **Paths served stay inside the project**: document and file routes reject `..` and absolute paths outside the project root.
- [ ] **External messages carry the minimum** (e.g. Telegram: tool, target, line counts), and only the owner's configured chat is obeyed.

---

## Failure-mode lessons

Each row points at a real incident in this repo and the criterion that would have caught it. Add a row per real incident.

| Incident | Criterion that would have prevented it |
|---|---|
| | |
