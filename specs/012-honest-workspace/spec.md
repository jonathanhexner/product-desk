# spec-012 — An honest workspace: real counts, dates, priority, specs as diagrams

**Status:** Code Review · owner (2026-12-28): "8 PRDs in progress, 24 specs in progress. how can this be?? ... I don't
want to see specs formatted as md files. I want proper graphical presentation ... 8 items that need decision. is that
really possible??? why no dates on anything? maybe need some priority? do we really have all these features in parallel?"

## 1. Objective
Every count the desk shows is true: answered questions stop counting, the same spec is counted once, and a spec that
says "In progress" but hasn't changed in 30 days shows as stalled with its date. Every ask and feature has a date and
a priority. A spec opens as a page of numbers and diagrams, not as a markdown file.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | A decision the agent marks answered (`answer` in the status file, e.g. answered in chat) no longer needs the owner, same as one in the answers file | `tests/test_honest.py::test_answered_in_status_file_is_not_a_notice` |
| R2 | ● | Every "needs you" item shows when it was asked (`asked`, else the feature's `updated`) and how long ago; every in-flight card shows its last update | `tests/test_honest.py::test_notices_have_since_and_sort_by_priority`; `tests/e2e/test_honest_e2e.py::test_needs_you_has_dates_and_do_first` |
| R3 | ● | Decisions and "you" steps may carry `priority` 1-3 (1 = do first, default 2); needs-you is sorted chat approvals, then priority, then oldest; the first item says "Do first" | same tests |
| R4 | ● | The desk reads each project's specs (`specs/*/spec.md`, `prds/*/prd.md`): title, status line, requirements done / total, last git change; one entry per spec folder | `tests/test_honest.py::test_spec_items_read_status_requirements_and_date` |
| R5 | ● | An open spec changed in the last 30 days is "in flight"; an open spec older than that is "stalled since <date>", folded, with a count; a project's in-flight count uses only the first | `tests/test_honest.py::test_stalled_specs_are_split_from_active`; `tests/e2e/test_honest_e2e.py::test_project_shows_stalled_specs_folded` |
| R6 | ● | "Everything" (the board) puts an old "In progress" spec in a Stalled lane with its date and counts a spec once even when the roadmap also lists it | `tests/e2e/test_honest_e2e.py::test_board_counts_once_and_shows_stalled` |
| R7 | ● | A spec opens as a page: status and date, requirement numbers and a progress bar, the objective, then each diagram in the spec drawn large under its section name; the full text is one tap away | `tests/e2e/test_honest_e2e.py::test_spec_opens_as_numbers_and_diagrams` |
| R8 | ● | The desk's conventions for agents say: record `answer` when the owner answers anywhere, set `asked` and `priority`, put one ask in one place | `tests/test_honest.py::test_agent_context_names_answer_asked_priority` |
| R9 | ● | Trip Notebook's feature pages corrected (5 decisions answered 27 Dec moved to history; the phone test asked once) | real: Trip Notebook needs-you shows 1 (the owner answered the tidy-names question at 19:32) |
| R10 | ● | Every project has a library: "How it works" (architecture views grouped: system, parts, flows, data, decisions, mocks; the system picture on top; out-of-date views flagged), "Roadmap" and "Reports" (newest first, dated); agents save a report per piece of work in `.desk/reports/` | `tests/test_honest.py::test_library_lists_views_plans_and_dated_reports`; `tests/e2e/test_honest_e2e.py::test_library_shows_architecture_roadmap_and_reports` |
| R11 | ● | A chat turn on the subscription says "no charge" (the estimate is what API prices would be); only a turn billed to a key shows a cost | `tests/e2e/test_desk_e2e.py::test_chat_stream_and_approval` |

**Definition of done:** R1-R9 ●, all tests pass, live desk restarted, both projects checked by screenshot.

## 3. Plan

```mermaid
flowchart TB
  A["status.py: Decision.answer, asked, priority; NextStep.priority, asked"] --> B["workspace.py: notices skip answered, since + priority, sorted"]
  C["specs_board.py (new): spec_items, lane, git dates, spec_page"] --> D["workspace.py timeline: specs; /api/specs, /api/spec/{folder}"]
  B --> E["workspace.js: dates, Do first, stalled fold, spec page"]
  D --> E --> F["home.js: board Stalled lane, count once"]
  F --> G["tests/test_honest.py, tests/e2e/test_honest_e2e.py"] --> H{{"R1-R8"}}
  G --> I["trip-notebook .desk/status fixed; live screenshots"] --> J{{"R9"}}
```

## 3a. Architecture

```mermaid
flowchart LR
  ST[("project .desk/status/*.json")] -- "files" --> WS["workspace.notices / timeline"]
  SP[("project specs/*/spec.md")] -- "files" --> SB["specs_board"]
  GIT[("project git")] -- "subprocess: git log --name-only" --> SB
  SB --> WS
  WS -- "HTTP /api/notices /api/timeline /api/specs /api/spec/{folder}" --> PG["workspace.js, home.js"]
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class specs_board {
    ✚ spec_items(project) List~SpecItem~
    ✚ spec_page(project, folder) SpecPage
    ✚ lane(status) str
  }
  class SpecItem {
    <<API>>
    ✚ folder: str
    ✚ title: str
    ✚ status: str
    ✚ lane: str
    ✚ changed: str
    ✚ stalled: bool
    ✚ req_done: int
    ✚ req_total: int
  }
  class SpecPage {
    <<API>>
    ✚ objective: str
    ✚ requirements: list
    ✚ diagrams: list
  }
  class Decision {
    ✎ answer: str
    ✎ asked: str
    ✎ priority: int
  }
  class Notice {
    <<API>>
    ✎ since: str
    ✎ priority: int
  }
  class Timeline {
    <<API>>
    ✎ specs: List~SpecItem~
  }
  class workspace_js {
    <<page>>
    ✚ renderSpec(r)
    ✎ noticeCard(n)
    ✎ renderProject(pid)
  }
  specs_board --> SpecItem
  specs_board --> SpecPage
  style specs_board fill:#E3F3E5,stroke:#3E8A4B
  style SpecItem fill:#E3F3E5,stroke:#3E8A4B
  style SpecPage fill:#E3F3E5,stroke:#3E8A4B
  style Decision fill:#FFF1D6,stroke:#C98A1B
  style Notice fill:#FFF1D6,stroke:#C98A1B
  style Timeline fill:#FFF1D6,stroke:#C98A1B
  style workspace_js fill:#FFF1D6,stroke:#C98A1B
```

## 4a. Code sketches

```python
# sketch, not final
def spec_items(project: Project, today: date | None = None) -> List[SpecItem]:
    """One per specs/<dir>/spec.md (or prds/<dir>/prd.md); changed = newest git commit touching the folder."""
```

```python
# sketch, not final
ACTIVE_DAYS = 30
stalled = item.lane in ("plan", "doing", "review") and (today - changed).days > ACTIVE_DAYS
```

```python
# sketch, not final
order = sorted(notices, key=lambda n: (n.kind != "approval", n.priority, n.since or "9999"))
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `product_desk/specs_board.py` | `SpecItem`, `SpecPage` | read a project's specs: status, requirements, diagrams, git date | `spec_items`, `spec_page`, `lane`, `specs_router` | `ACTIVE_DAYS` | ● |
| `product_desk/library.py` | `Library`, `Doc`, `Group` | a project's architecture views, roadmap and reports | `library`, `library_router` | `GROUPS` | ● |
| `tests/test_honest.py` | – | R1-R5, R8 | 5 tests | – | ● |
| `tests/e2e/test_honest_e2e.py` | – | R2, R3, R5-R7 | 4 tests | – | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `product_desk/status.py` | `Decision`, `NextStep` | no answer, date or priority | `answer`, `asked`, `priority` | R1-R3 | ● |
| `product_desk/workspace.py` | `notices`, `timeline`, `Notice`, `Timeline`, `InFlight` | answered-in-chat still counts; no dates; file order | skips answered; `since`, `priority`, sorted; `specs` | R1-R5 | ● |
| `product_desk/agent_context.py` | conventions text | – | answer, asked, priority, one ask in one place | R8 | ● |
| `product_desk/app.py` | `create_app` | – | includes `specs_router` | R4, R7 | ● |
| `product_desk/static/workspace.js` | `noticeCard`, `renderProject`, `renderProjects`, new `renderSpec` | no dates; specs invisible | dates, Do first, active specs, stalled fold, spec page | R2-R7 | ● |
| `product_desk/static/home.js` | `lane`, `tally` | stale "In progress" counted; roadmap + specs twice | Stalled lane with dates; one count per spec folder | R6 | ● |
| `product_desk/static/desk.js` | `DeskDoc` | – | `embedText` (draw a markdown snippet, e.g. one diagram) | R7 | ● |

## Decisions (taken, reversible)
- 30 days without a commit = stalled. A spec's own status line stays as written; the desk adds the date next to it.
- Priority is set by the agent (it knows what blocks what); the desk only sorts and labels.
- Specs are read straight from the repo, so projects without feature pages (Albumify) still get an honest board.

## Risks
- A spec whose status line uses unusual words lands in "Other", as on today's board.

## PRD store
No database: PRDs, specs and feature pages stay files in each project's git repo (history, review and diff come
free, and the agent edits them where it works). The desk reads them on each request and caches git dates per commit;
`/api/specs` and `/api/library` are the queryable index. A database becomes worth it only for search across many
projects or for state the owner edits outside git.

## Non-goals
- Closing old specs for the owner; the stalled list makes them visible, the owner decides.
