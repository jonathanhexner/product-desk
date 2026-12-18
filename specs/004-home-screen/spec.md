# spec-004 — Home screen

**Status:** Code Review (built 2026-12-18 on the owner's "just do it"; waiting for the owner's own try) · **Created:** 2026-12-18 · **Roadmap:** Stage 2 add-on · **Depends on:** spec-001 (navigator, sessions, actions) · **Brief:** [brief.html](brief.html) · **Origin:** owner, 2026-12-18 ("it feels too close to reading a document. I need something more visual"; "add a visual home screen")

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · unmarked = unchanged.</p>

## 1. Objective

When no document is open, the document pane shows a visual overview instead of "Pick a document": every project as a tile with a progress bar, a status board (lanes) built from the navigator's status columns, counts for lists, recent sessions to resume and the action buttons.
Built only from the existing APIs; nothing project-specific.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | The home screen shows in the document pane on load, after a project switch, and from a **Home** button in the header; opening a document replaces it | `tests/e2e/test_home_e2e.py::test_home_shows_board_lists_and_actions` |
| R2 | ● | Every navigator section whose items mostly carry a status becomes a board with lanes Planned / In progress / In review / Done / Parked (+ Other); a status goes to the lane whose keyword appears first in it | `tests/e2e/test_home_e2e.py::test_home_lane_keywords`, `::test_home_shows_board_lists_and_actions` |
| R3 | ● | Done and Parked lanes show their newest few cards with "Show all N"; a card opens its document | `tests/e2e/test_home_e2e.py::test_home_shows_board_lists_and_actions` |
| R4 | ● | Sections without statuses show as a tile with the item count and the first three items | `tests/e2e/test_home_e2e.py::test_home_shows_board_lists_and_actions` |
| R5 | ● | A tile per project: name, "N of M done", a stacked progress bar, "N waiting for you"; a click switches project | real: Albumify / product-desk / Trip Notebook tiles, 2026-12-18 (updates.md) |
| R6 | ● | Recent sessions (up to 4) with **Resume**; the project's actions as buttons that start the chat's own action (input and asks-first still apply) | `tests/e2e/test_home_e2e.py::test_home_action_starts_the_chat_action` |
| R7 | ● | The home screen refreshes when the project's files change, an approval arrives or ends, or a turn ends | code: `DeskHome.refresh` on `files`, `approval`, `approval_done`, `turn_done`, `session_switched` |
| R8 | ● | Generic: no project names in the new code; uses only `/api/projects`, `/api/nav`, `/api/sessions`, `/api/actions` | `tests/test_generic.py::test_no_project_names_in_package` |

**Definition of done:** every row ● with evidence in updates.md; full suite green on Windows; `/code-review` → REVIEW.md with no High finding; the owner tried it.

## 3. Plan

```mermaid
flowchart LR
  A["home.js + home.css<br/>tiles, board, lists, sessions, actions"] --> B["desk.js: showHome()<br/>Home button, hide on openDoc, refresh on files"]
  B --> C["tests/e2e/test_home_e2e.py"]
  C --> D{"check R1-R8"}
```

## 3a. Architecture

```mermaid
flowchart LR
  page["desk page (desk.js)"] -- "showHome / openDoc" --> home["home.js (DeskHome)"]
  home -- "HTTP GET" --> api["/api/projects, /api/nav, /api/sessions, /api/actions"]
  home -- "HTTP POST resume" --> sess["/api/projects/pid/sessions/sid/resume"]
  home -- "clicks the chat's action button" --> act["actions.js"]
  ws["project WebSocket"] -- "desk:event" --> home
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class DeskHome {
    <<page>>
    ✚ show(pid)
    ✚ hide()
    ✚ refresh()
    ✚ lane(status) str
  }
  class DeskDoc {
    <<page>>
    open(path)
    ✚ home()
  }
  style DeskHome fill:#E3F3E5,stroke:#3E8A4B
  style DeskDoc fill:#FFF1D6,stroke:#C98A1B
```

## 4a. Code sketches

```js
// sketch, not final: the lane whose keyword appears earliest in the free-text status
// "In Progress - P0 done" -> doing; "Implemented 2026-10-23, P3 open" -> done
function lane(status) { /* earliest keyword match over LANES[].words, else "other" */ }
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `product_desk/static/home.js` | DeskHome | Build and refresh the home screen | show, hide, refresh, lane | LANES, FOLDED | ● |
| `product_desk/static/home.css` | – | Home screen styles, lane colours (light and dark) | – | – | ● |
| `tests/e2e/test_home_e2e.py` | – | Browser checks for R1-R4, R6 | – | – | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `product_desk/static/desk.js` | showHome, openDoc, connect, DeskDoc | "Pick a document" text | home screen; Home button state; refresh on file change | R1, R7 | ● |
| `product_desk/static/index.html` | header | – | Home button; loads home.js / home.css | R1 | ● |
| `tests/e2e/test_actions_e2e.py` | test_action_buttons_send_turns | buttons found by name on the whole page | scoped to the chat's `#actions` (home has a button with the same name) | R6 | ● |

## Decisions

- 2026-12-18: owner chose "just do it" (build first, this spec for the record).
- Lanes come from keywords in the free-text statuses, not a new desk.yaml field, so every project reads well without changes.

## Risks

- A free-text status can land in the wrong lane ("P0-P1 done; P2 code-complete" reads as Done). The card shows the full status; a `lanes:` map in desk.yaml can come later if it matters.
- Project tiles count items on every board, so a project with both a roadmap table and spec files counts specs twice.

## Non-goals

- Drag and drop between lanes (it would edit the project's files).
- Charts over time.
