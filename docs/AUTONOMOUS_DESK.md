# Autonomous desk: ask once, then build, seen through the project's views

**Drafted 2026-12-20 in the sim-bench session; revised the same day** after six independent reviews (three app
developers, three software architects) and the owner's 25 answers (rounds 2 and 3, recorded in section 9).
This is the plan specs 005-008 are cut from.

The essence of product-desk: **a simple way to interact with your code project through a set of views**
(UI mocks, system and subsystem diagrams, flowcharts linked to modules, class diagrams, modules, data contracts,
states, the PRDs themselves). Every feature updates the views it touches. The owner looks at them, asks about
them and decides from the phone; the agents keep them true.

## 1. The goal in one picture

```mermaid
flowchart LR
  O([Owner, from the phone]) -->|answers decision cards, asks, looks at views| P
  subgraph P[Project page]
    FP["feature pages<br/>stage · next steps you / Claude · decisions"]
    V["views<br/>system · subsystems · flows · classes ·<br/>modules · contracts · mocks · PRDs"]
  end
  subgraph L[Loop, per feature]
    direction LR
    PRD[1 PRD] --> PR{{3 PRD reviewers}}
    PR -->|clean| B[2 Build]
    B --> BR{{3 code reviewers + views check}}
    BR -->|clean| S[3 Real scenarios]
    S --> SR{{UI, product, user}}
    SR -->|clean| M[4 CI green, merge by policy]
    M --> VU[5 Views stamped]
    VU --> PRD
  end
  L -->|writes| FP & V
  P -->|answers| L
```

## 2. The views (the core)

| | Decision (owner, 2026-12-20) |
|---|---|
| Where | In each repo under `arch/`, indexed by `arch/views.yaml` (main modules with path globs; views with kind, file, modules covered, commit last checked). Formats: Markdown with mermaid, HTML/JS pages, JSON Schema. |
| Which | UI mocks per feature, system, subsystems, flowcharts linked to modules, class diagrams, main modules, data contracts, sequences, state machines, data model, deployment and environments, module dependency graph, decision log (ADR), test map, pipeline and data flow, experiment results, "changed by this feature" overlay, and the PRDs themselves. API surface only where a project has one. |
| How made | Generated from the code where possible (class diagrams, import graph, JSON Schema of contracts: `python -m product_desk.views generate`); Claude draws the rest (system, subsystems, flows). |
| Stale | A view is stale when a file of its modules changed since the commit it was checked at. A stale view blocks the build round and CI (`views check`). After the commit that updates a view: `views stamp`. |
| UI mocks | A mock in the PRD, replaced by real phone-width screenshots after the build. |
| On the phone | Look, and talk about them in the chat; voice from ChatGPT while driving (section 6). |
| Existing projects | One read-only first pass drafts every view from the code, marked with how sure it is; the owner fixes it. |

Built so far (spec-005 part 2): `views.py` (index, stale check, generate, stamp), the Views list in the navigator
with stale / unchecked badges, product-desk's own `arch/` (19 views), CI running the check.

## 3. Working rules (apply per project, opt-in)

| Rule | What it means in practice |
|---|---|
| **Ask once** | Before a run of work starts, every open decision is gathered into one decision sheet, answered in one sitting. |
| **Assume, don't wait** | A question that comes up mid-work gets the recommended option, logged as **assumed** in the decision log. The owner can overrule later; that becomes new work. |
| **Stop only for the irreversible** | Going public, spending over the daily cap, deleting real data, legal or privacy text, database migrations and production switches, or an end goal that is truly unclear. |
| **Questions are pictures** | A decision card is one diagram + 2-3 options, the recommended one first, one line each, plus "Other…" and a note. |
| **Rework is capped** | Two rounds of fix-after-review, then the open point becomes an assumed decision or a card. |
| **Views stay true** | A feature is not done while any view it touched is stale. |
| **Merge by policy** | Per project: auto-merge, owner approval, or **the agent judges** (default): it merges by itself only when all reviewers are clean and nothing risky changed (migration, settings or flags, deleting data, public text, security); otherwise a card. |
| **One update a day** | Shipped, assumed, waiting, next, time and estimated cost. |

Opt-in per project (owner, r20): product-desk and trip-notebook first; sim-bench keeps "never build without an
explicit ask" until it opts in. These rules go into each project's `CLAUDE.md` when it opts in.

## 4. The review rounds

| Round | Reviewer 1 | Reviewer 2 | Reviewer 3 | Goes back to |
|---|---|---|---|---|
| PRD | **Clarity**: anything an implementer would have to guess | **Fit**: roadmap, end goal, other features, views touched | **Reuse and tests**: existing code to generalise; a test per requirement | PRD |
| Build | **Rules**: the repo's CLAUDE.md and review checklist (its own lint tools) | **Matches the PRD**, nothing extra | **Hygiene**: hard-coded values, scattered settings, duplication, coverage; **views check** | Build or PRD |
| Real use | **UI**: screens at phone width, mock vs screenshot | **Product**: serves the end goal | **User**: the project's own real-data scenarios, end to end | Build or PRD |

Each reviewer is its own read-only agent and sees the work and the rules, not the other reviewers.

## 5. Architecture, in phases

```mermaid
flowchart LR
  subgraph Phone["Owner's phone"]
    APP["Desk page, phone layout<br/>project page · feature pages · views · chat"]
    CG["ChatGPT voice"]
  end
  subgraph PC["Owner's PC (the runner)"]
    TS["tailscale serve (tailnet only)<br/>+ Funnel door /voice (phase 2)"]
    DESK["Desk 127.0.0.1<br/>guard: tailnet name + owner login"]
    LOOP["Loop: pipeline templates,<br/>worktrees, tests, git"]
    REPO[("Repos: code, arch/, .desk/status")]
  end
  SB[("Supabase cloud copy<br/>phase 3, listed projects only")]
  APP == "phase 1: Tailscale, built" ==> TS --> DESK
  CG -. "phase 2: MCP over Funnel, sign-in" .-> TS
  DESK --> LOOP --> REPO
  DESK -. "phase 3: mirror" .-> SB
  APP -. "phase 3: when the PC is off" .-> SB
```

| Phase | What | Status |
|---|---|---|
| 1 | **Phone through Tailscale**: the desk stays bound to 127.0.0.1; `tailscale serve` gives an HTTPS address only the owner's devices reach; the guard checks the tailnet name and the owner's Tailscale login; a stable token keeps the phone's link working. Phone layout (Home / Browse / Chat). Feature pages from `.desk/status/<id>.json`. | **Built 2026-12-20** (spec-005 part 1) |
| 2 | **Voice from ChatGPT**: a small read-and-request MCP endpoint behind a Funnel door with its own sign-in: status, what's new, issues, where we are stuck, add a request, answer a card; never start runs or merges. Tested first: whether ChatGPT's voice mode can call connector tools. Fallback: voice in our own page. | next (spec-006) |
| 3 | **Supabase cloud copy**: status, cards and views mirrored for the projects the owner lists, readable when the PC is off; open sign-in (Google) with row-level security tested per table from day one. | later (spec-008) |

## 6. Specs (reordered by the owner's answers)

```mermaid
flowchart TB
  S5["spec-005 Phone desk, feature pages, views<br/>(parts 1-2 built 2026-12-20)"]
  S6["spec-006 Voice from ChatGPT (Funnel + MCP)"]
  S7["spec-007 Autonomous loop: review templates,<br/>views check, merge policy, feature queue, long jobs"]
  S8["spec-008 Cloud copy on Supabase"]
  S5 --> S6
  S5 --> S7
  S7 --> S8
  S6 --> S8
```

### spec-005 Phone desk, feature pages, views
- **Built:** Tailscale access and guard; phone layout; feature pages with decision cards (answers in
  `<id>.answers.json`, Claude writes only `<id>.json`); desk.yaml `status_dir` and `lifecycle`; views index,
  generate, check, stamp; Views in the navigator; CI (Windows) with the views check; the agent is told these
  conventions in every desk chat.
- **Left:** start the desk at Windows sign-in (needs the owner's OK); the first pass of views for trip-notebook
  and sim-bench; a project-level overview page (all features, views changed this week); real screenshots
  replacing mocks after a build; the "changed by this feature" overlay.

### spec-006 Voice from ChatGPT
- MCP server inside the desk at `/voice/mcp`, Funnel on that path only, OAuth or a long secret; tools:
  `whats_new`, `project_status`, `open_decisions`, `answer_decision`, `add_request`, `ask` (read-only agent turn).
- Test first; if voice mode can't call tools, voice input in our own page.

### spec-007 Autonomous loop
- Pipeline templates `prd` and `build` (reuse `full`'s worktree, test command and budget), the reviewer
  skills of section 4, the views check in the build round, merge policy per project, the feature queue from
  tagged ROADMAP.md rows, long jobs parked while the loop moves on, the decision log in `arch/adr/`.
- Runs around the clock on the subscription (owner, r15); the daily cap ($20, estimated) stops new stages and
  sends a card; hitting the plan's usage limit pauses the loop and says so.

### spec-008 Cloud copy on Supabase
- As in the first draft (schema with row-level security, sign-in, runner link, inbox, history), but only a
  mirror for the listed projects; the repo stays the source of truth for views and status.

## 7. What the owner gives once

See the setup guide (claude.ai artifact "Desk Setup Guide"): Tailscale on PC and phone (done), Serve enabled
(done), GitHub CI and auto-merge (agreed), ChatGPT developer mode (to find together), Funnel (when voice is
built), Supabase and Google sign-in (phase 3), Play account and API key (only if sold).

## 8. Risks and limits

- **The PC must be on** in phases 1-2; the phone shows nothing when it is off. Phase 3 fixes reading and answering.
- **Trust boundary:** a phone request is trusted because Tailscale vouches for the owner's login on the
  owner's devices; Funnel requests carry no login and are refused by the guard. The voice door gets its own
  sign-in and a narrow tool list.
- **Subscription use:** dollars shown are estimates; the real limit is the plan's usage cap. Selling needs
  customer API keys, billing, terms and privacy text.
- **Views can be wrong** where Claude draws them; generated views and the stale check limit the drift.
- **Assumed decisions can be wrong;** they are logged and shown daily, and the irreversible ones are never assumed.

## 9. Owner answers, 2026-12-19/20

| # | Question | Answer |
|---|---|---|
| fp1-3 | Feature page like trip-notebook's? Reach the phone how? When? | Yes; a web application; just do it |
| r1 | Phone opens to | The project page |
| r2 | Views live | In the repo (also HTML, JS) |
| r3 | Made how | From the code where possible, Claude draws the rest |
| r4 | Stale view | Blocks the build round and CI |
| r5 | Which views | All proposed except API surface (where none), plus the PRDs |
| r6 | UI mocks | Mock in the PRD, then real screenshots |
| r7 | On the phone | Look and chat; voice from ChatGPT while driving, about anything |
| r8 | Existing projects | One read-only first pass (no extra cost: the subscription) |
| r9, r21 | First phone step | Tailscale now, Supabase later |
| r10 | From the phone | Everything the desk does, from the owner's devices |
| r11 | Cloud sync | Only listed projects; more over time |
| r12 | Cloud sign-in | Open (ready to sell) |
| r13, r24 | Reaching main | A policy per project; default: the agent judges |
| r14 | CI | GitHub Actions on Windows |
| r15 | Unattended runs | Around the clock |
| r16 | Daily limit | $20 (estimated) |
| r17 | Next feature from | ROADMAP.md rows, tagged |
| r18 | Long jobs | Park and move on |
| r19 | Decisions kept | Page / cloud + `arch/adr/` |
| r20 | Rules apply to | Per project: product-desk and trip-notebook first |
| r22 | Voice route | Test through a Funnel door first |
| r23 | Voice may | Ask, add requests, answer cards; never start runs or merges |
| r25 | Build first | Views and project page on the phone, then voice |

## 10. Not in this plan

Billing, cloud runners, an iPhone store app, multi-runner scheduling, several users per workspace (until it is sold).
