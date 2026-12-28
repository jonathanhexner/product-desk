# product-desk — Roadmap

The one roadmap for this repo. Every spec gets a row in the Specs table; stage and decision changes are recorded here.
**Status as of 2026-12-20.** Interactive version with product mock, system design, subsystems and roadmap: [docs/roadmap.html](docs/roadmap.html).

## Colour key

| Colour | Means |
|---|---|
| 🟩 Done | built, automated tests pass, and tried for real on a real project |
| 🟦 Built | built and automated tests pass, not yet tried for real |
| 🟨 Partly | some of it built (the row says which part) |
| ⬜ To do | not started |
| 🟥 Waiting on owner | can't move until the owner decides or supplies something |

## Work breakdown (one box = one feature)

```mermaid
flowchart LR
  D[product-desk]
  D --> S1[Stage 1: thin desk]
  D --> S2[Stage 2: full desk]
  D --> P2[spec-002: personas, feedback, review]

  S1 --> A1[1.1 Start safely on this PC]
  S1 --> A2[1.2 Project settings file]
  S1 --> A3[1.3 Navigator lists]
  S1 --> A4[1.4 Project switcher]
  S1 --> A5[1.5 Document viewer]
  S1 --> A6[1.6 Live refresh on file change]
  S1 --> A7[1.7 Chat with the agent]
  S1 --> A8[1.8 Approve / Deny on the page]
  S1 --> A9[1.9 Approve / Deny on the phone]
  S1 --> A10[1.10 Stop button]
  S1 --> A11[1.11 Plain errors, subscription sign-in]
  S1 --> A12[1.12 Week of real use]

  S2 --> B1[2.1 Saved sessions, resume]
  S2 --> B2[2.2 One-click actions]
  S2 --> B3[2.3 Layouts and roles]
  S2 --> B4[2.4 Second project works]
  S2 --> B5[2.5 Code review of spec-001]

  P2 --> C0[3.0 Owner approves spec-002]
  P2 --> C1[3.1 Ask a persona]
  P2 --> C2[3.2 Like / Dislike / Question]
  P2 --> C3[3.3 Code review on the desk]
  P2 --> C4[3.4 Spec format check]
  P2 --> C5[3.5 Works on sim-bench]

  classDef done fill:#CDEFD3,stroke:#3E8A4B,color:#000
  classDef built fill:#D6E8FA,stroke:#2E6DB4,color:#000
  classDef part fill:#FFF1C2,stroke:#C98A1B,color:#000
  classDef todo fill:#EEEEEE,stroke:#888,color:#000
  classDef owner fill:#F9D3D3,stroke:#B33,color:#000
  class A1,A2,A3,A4,A5,A6,A7,A8,A10,A11,B4,B5,C0,C5 done
  class B1,B2,B3,C1,C2,C3,C4 built
  class A9,A12 owner
  class D,S1,S2,P2 todo
```

## Feature list

### Stage 1 — thin desk (spec-001 W1-W3) · gate: the owner uses it for a week on a real project

| # | Feature (what you get) | State | Automated tests | Tried for real |
|---|---|---|---|---|
| 1.1 | One command starts the desk; only this PC's browser can use it | 🟩 Done | yes | yes: sim-bench, foreign page refused |
| 1.2 | Per-project settings file (`.desk/desk.yaml`), plain error when wrong | 🟩 Done | yes | yes |
| 1.3 | Navigator: specs, open tasks, tables listed on the left | 🟩 Done | yes | yes: 113 sim-bench specs |
| 1.4 | Project switcher; badge when another project waits for an approval | 🟩 Done (badge tried for real 2026-12-18; it updates on page load, not live: TODO) | yes | yes |
| 1.5 | Document viewer: HTML as is, Markdown rendered, diagrams drawn | 🟩 Done | yes, also in a browser | yes: sim-bench spec 115 |
| 1.6 | Open document and navigator refresh within 3 s; outside edits flagged | 🟩 Done | yes, also in a browser | yes: 0.33 s |
| 1.7 | Chat with the Claude Code agent inside the project, streamed, with cost per turn | 🟩 Done | yes, also in a browser | yes: two projects, two answers |
| 1.8 | Approve / Deny cards on the page, questions and plans too; git commit / push always asks | 🟩 Done | yes, also in a browser | yes: scratch project |
| 1.9 | Approve / Deny from the phone (Telegram) | 🟥 Built and wired to the owner's bot (test message sent 2026-12-18); waiting on one real Approve tap | yes (fake Telegram) | **no** |
| 1.10 | Stop button cuts a running answer cleanly | 🟩 Done | yes, also in a browser | yes: stopped at 2.2 s |
| 1.11 | Plain error messages with Retry; uses your subscription, not the API key | 🟩 Done | yes | yes |
| 1.12 | **Gate:** a week of real use | 🟥 Waiting on owner: not started, project not chosen | – | – |

### Stage 2 — full desk (spec-001 W4-W7) · gate: two projects work with only a `desk.yaml` each; review with no High finding

| # | Feature | State | Size |
|---|---|---|---|
| 2.1 | Session list per project; continue an old session after a restart | 🟦 Built (W4, 2026-12-18): picker above the chat, resume via the SDK; real check: agent recalled a code word after close + resume | ~½ day |
| 2.2 | One-click action buttons from `desk.yaml` | ✅ Built (W5, 2026-12-18): buttons, `{input}`, asks before `needs_approval`; git-always-asks guard from 1.8 | ~½ day |
| 2.3 | Layouts and roles: show / hide panes, pick a role, briefs open at that role's tab; the chat is an open / close panel in every role | 🟩 Built 2026-12-18 (W6), waiting on owner's try | ~1 day |
| 2.4 | A second project works with only its `desk.yaml` | 🟩 Done 2026-12-18: a copy of sim-bench with only its desk.yaml: navigator, documents, chat, switcher badge ([updates](specs/001-desk-core/updates.html)) | ~½ day |
| 2.5 | `/code-review` of spec-001 → REVIEW.md, close-out | 🟩 Done 2026-12-18: [REVIEW](specs/001-desk-core/REVIEW.md) (self-review): 1 High (bot token in the console log) fixed; spec-001 Implemented | ~½ day |

### spec-002 — personas, feedback, code review on the desk · needs Stage 1 done

| # | Feature | State | Size |
|---|---|---|---|
| 3.0 | Owner approves the spec (brief is written; trial settings agreed) | 🟩 Done: approved 2026-12-18 | – |
| 3.1 | "Ask the architect / CEO / ..." on any document or section; "Ask all" with a $1 cap | 🟦 Built 2026-12-18: read-only personas, $1 cap per click; real check: architect on spec-001, ~$0.10 | ~1 day |
| 3.2 | Like / Dislike / Question on every section, saved to `feedback.md` | 🟦 Built 2026-12-18 (R5, R7 partly: on-finding buttons and question → persona still to do) | ~1 day |
| 3.3 | Code review button; findings table with Accept / Waive / Fix; High finding blocks "Implemented" | 🟦 Built 2026-12-18; real run in 3.5: the CLI uses the project's own `/code-review` command | ~1 day |
| 3.4 | Navigator flags a spec missing any of its eight sections | 🟦 Built 2026-12-18 (⚠ format badge) | (in 3.3) |
| 3.5 | Same on sim-bench with only its `desk.yaml` | 🟩 Done 2026-12-18 on a copy: persona from a picked heading, feedback saved, real `/code-review`; found and fixed: older REVIEW.md layouts read as 0 findings (did not block Implemented) | ~½ day |

## Speed-up with parallel agents

Each work package below touches mostly different files, so separate agents in separate git worktrees (copies of the
repo) can build them at the same time. The shared files (`app.py`, `desk.js`, `index.html`) are merged by one agent at the end.

```mermaid
flowchart TB
  O1[Owner: approve spec-002, name 2nd project, Telegram token]:::owner
  subgraph Wave1[Wave 1: in parallel, ~1 day]
    W4[Agent A: 2.1 sessions]
    W5[Agent B: 2.2 actions]
    W6[Agent C: 2.3 layouts, roles]
  end
  subgraph Wave2[Wave 2: in parallel, ~1 day]
    X1[Agent A: 3.1 personas]
    X2[Agent B: 3.2 feedback]
    X3[Agent C: 3.3 + 3.4 review]
  end
  M1[Merge + full tests]
  M2[Merge + full tests]
  R[2.4 + 3.5 second project, sim-bench; 2.5 code review]
  O1 --> Wave1 --> M1 --> Wave2 --> M2 --> R
  classDef owner fill:#F9D3D3,stroke:#B33,color:#000
```

| | One agent, in order | Parallel agents |
|---|---|---|
| Code time, Stage 2 + spec-002 | ~6-7 working days (estimate); W1-W3 were estimated at 4 days and took 1 | ~3 days |
| Token cost | 1× | ~1.3× (merges, re-runs, each agent re-reads the code) |
| Risk | low | merge conflicts in the shared page files |
| What it can't speed up | the week of real use, the Telegram token, spec-002 approval, your reviews | same |

## Specs

| Spec | Title | Stage | Status | Links |
|---|---|---|---|---|
| [001](specs/001-desk-core/spec.html) | Desk core: navigator, documents, chat with the agent, approvals; later sessions, actions, layouts, roles | 1, then 2 | Implemented 2026-12-18: W1-W7 built; works on a sim-bench copy with only its desk.yaml; [REVIEW](specs/001-desk-core/REVIEW.md) 0 open High (self-review); open: your Telegram tap (R9) and the week of real use | [brief](specs/001-desk-core/brief.html) · [tasks](specs/001-desk-core/tasks.html) · [updates](specs/001-desk-core/updates.html) · [review](specs/001-desk-core/REVIEW.html) |
| [002](specs/002-personas-feedback-review/spec.html) | Personas, feedback and code review on the desk | 2 | In Progress: approved 2026-12-18; 3.1-3.4 built; 3.5 checked on a sim-bench copy 2026-12-18; open: buttons on findings, question → persona, its own REVIEW.md | [brief](specs/002-personas-feedback-review/brief.html) · [tasks](specs/002-personas-feedback-review/tasks.html) · [updates](specs/002-personas-feedback-review/updates.html) |
| [003](specs/003-ask-from-page/spec.html) | Ask and edit from the page: Ask mode in the document pane; click any element, ask the agent or ask for an edit (Approve / Deny, live refresh) | 1 add-on | Code Review: approved and built 2026-12-04; synced with Stage 2 and spec-002 2026-12-18 (L1 L3 L4 L5 fixed); [REVIEW](specs/003-ask-from-page/REVIEW.md) 0 High; waiting for your own try | [brief](specs/003-ask-from-page/brief.html) · [tasks](specs/003-ask-from-page/tasks.html) · [updates](specs/003-ask-from-page/updates.html) |
| [004](specs/004-home-screen/spec.html) | Home screen: project tiles, status board with lanes, list counts, sessions to resume, action buttons; shown when no document is open | 2 add-on | Code Review: built 2026-12-18 on the owner's "just do it"; 3 browser tests, checked on the owner's three projects; waiting for your try | [brief](specs/004-home-screen/brief.html) · [tasks](specs/004-home-screen/tasks.html) · [updates](specs/004-home-screen/updates.html) |
| [005](specs/005-phone-desk/spec.html) | Phone desk, feature pages, architecture views: Tailscale access, phone tabs, a page per feature with decision cards, `arch/` views with a stale check, CI | 3 | In Progress: parts 1-2 built 2026-12-20 on the owner's "just do it"; open: first pass of views for trip-notebook and sim-bench, start at sign-in, your phone try, its REVIEW.md | [tasks](specs/005-phone-desk/tasks.html) · [updates](specs/005-phone-desk/updates.html) · [plan](docs/AUTONOMOUS_DESK.md) |
| [009](specs/009-workspace/spec.html) | The owner's workspace: start on the projects, what needs you, timelines, back + breadcrumbs, feature tabs (PRD, views, screens, opinions, notes), personas' opinions at every stage, feature chat | 3 | Built 2026-12-27 from the owner's mock answers; open: the owner's try on phone and PC | [spec](specs/009-workspace/spec.html) |
| [010](specs/010-start-from-phone/spec.md) | Start and ship an app from the phone: + New app, Open app, Chat on every project; fewer approval cards; built apps can't touch the desk | 3 | Built 2026-12-28; 3 apps built through it, 10 testers, fixes in; open: the owner's own try from the phone | [spec](specs/010-start-from-phone/spec.md) |
| [011](specs/011-chat-markdown/spec.md) | Claude's chat replies show as formatted text (bold, lists, code, tables, links), never running HTML | 3 | Built 2026-12-28 | [spec](specs/011-chat-markdown/spec.md) |
| [012](specs/012-honest-workspace/spec.md) | An honest workspace: answered questions stop counting, dates and priority on every ask, stalled specs by git date, specs as diagrams, a library (architecture, roadmap, reports) | 3 | Built 2026-12-28 | [spec](specs/012-honest-workspace/spec.md) |

**Code:** `main` (created 2026-12-18 from `poc/persona-pipeline`, which contains `spec/001-w1`), pushed to the public repo github.com/jonathanhexner/product-desk. 287 tests pass (42 in a browser), 2026-12-18 on `feat/home-screen`.

## Decisions

- 2026-11-27: generic tool in its own repo (`product-desk`), split out of sim-bench spec-121. sim-bench adopts it later with one `.desk/desk.yaml`.
- 2026-11-27: local only, no GitHub remote until the owner says (public or private still open).
- 2026-11-28: agent turns use the subscription login; the desk strips `ANTHROPIC_API_KEY` from the agent's environment.
- 2026-11-28: browser tests (Playwright) pulled forward from W6 into W3.
- 2026-11-28: spec-002 trial settings: feedback.md in git; personas read the whole repo, read-only; Ask all capped at $1.00 per click.

- 2026-12-18 (owner): the desk felt "too close to reading a document"; add a visual home screen, "just do it" (spec-004, written after the build).
- 2026-12-18 (owner, on the status page): commit the pipeline work (done, `main` created); Stage 2 before the pipeline; phone approvals reuse the owner's existing Telegram bot (configured, test message sent); week of real use on **trip-notebook and sim-bench** (`.desk/desk.yaml` in both, kept out of their git via `.git/info/exclude`); second project = sim-bench; **spec-002 approved**; spec-003 own try later, sync it with the latest work first; the chat stays available in every layout and role, as an open / close panel (no role hides it); **public GitHub repo** (github.com/jonathanhexner/product-desk, `main` pushed).

- 2026-12-20 (owner, 25 answers on the round 2/3 page): the views are the core of the product, kept in each repo under `arch/`, generated where possible, a stale view blocks the build; phone first through Tailscale, Supabase cloud copy later; voice from ChatGPT tested through a Funnel door; merge policy per project (default: the agent judges); "ask once" rules opt-in per project (product-desk and trip-notebook first). Plan: [docs/AUTONOMOUS_DESK.md](docs/AUTONOMOUS_DESK.md); decisions: [arch/adr](arch/adr/README.md).

## Open questions (owner)

None open (all answered 2026-12-18). Still owed by the owner: the week of real use, and one tap on a Telegram approval to close 1.9.
