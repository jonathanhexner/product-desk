# spec-005 — Phone desk, feature pages and architecture views

**Status:** In Progress · owner said "just do it" (fp3, 2026-12-19); parts 1-2 built 2026-12-20 · plan: [docs/AUTONOMOUS_DESK.md](../../docs/AUTONOMOUS_DESK.md)

## 1. Objective
Use the desk from the phone, see every feature as a page like the trip-notebook desk (stage, next steps you / Claude,
decision cards), and see the project through views that stay true to the code.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | The phone reaches the desk through `tailscale serve`; the desk stays bound to 127.0.0.1 | `tests/test_phone.py::test_owner_device_through_serve_is_allowed`; real: phone address `https://<pc>.<tailnet>.ts.net` returns the page |
| R2 | ● | Only the owner's Tailscale login on the desk's tailnet name gets in; Funnel and other users are refused | `tests/test_phone.py::test_no_tailscale_user_is_refused`, `::test_other_tailscale_user_is_refused`, `::test_lan_address_still_refused` |
| R3 | ● | The phone's link survives restarts (stable token outside every repo) | `tests/test_phone.py::test_stable_token_survives_restart` |
| R4 | ● | At 700 px and below: one pane at a time, Home / Browse / Chat tabs, a badge when an approval waits, no side scroll | `tests/e2e/test_desk_e2e.py::test_phone_width_has_no_side_scroll`, `tests/e2e/test_phone_e2e.py::test_chat_tab_badge_when_approval_waits` |
| R5 | ● | A feature page drawn from `<status_dir>/<id>.json`: headline, now, stages, next steps you / Claude, decisions, lifecycle, details, links | `tests/e2e/test_phone_e2e.py::test_feature_page_on_a_phone_saves_an_answer` |
| R6 | ● | A tap saves the answer to `<id>.answers.json`, never to the status file; "Other…" when allowed | `tests/test_status.py::test_answer_saved_to_answers_file_not_status_file`, `::test_free_text_refused_when_other_not_allowed` |
| R7 | ● | Home shows "In flight" cards with "N for you"; the page follows the status file live | `tests/e2e/test_phone_e2e.py::test_feature_page_follows_the_status_file` |
| R8 | ● | desk.yaml `status_dir` and `lifecycle` (default 9 steps) | `tests/test_status.py::test_lifecycle_from_desk_yaml` |
| R9 | ● | `arch/views.yaml` index; stale when a module changed since the view's commit; `check` fails CI on stale or uncovered | `tests/test_views.py::test_module_change_makes_view_stale_until_view_updated`, `::test_module_without_view_is_reported` |
| R10 | ● | Generated views: class diagrams, module graph, JSON Schema contracts | `tests/test_views.py::test_generated_class_diagram_and_deps_come_from_code`, `::test_json_schema_view` |
| R11 | ● | Views in the navigator with stale / unchecked badges; diagrams readable on a phone | `tests/test_views.py::test_navigator_reader_lists_views_with_stale_warning`; real: product-desk System view at 412 px |
| R12 | ● | The agent is told the conventions (status files, answers, views commands) in every desk chat | `tests/test_status.py::test_agent_is_told_the_desk_conventions` |
| R13 | ● | product-desk keeps its own views; CI runs the views check and the tests on Windows | `tests/test_views.py::test_product_desk_own_views_are_complete`; `.github/workflows/ci.yml` |
| R14 | ○ | First pass of views for trip-notebook and sim-bench | real: their Views lists |
| R15 | ○ | The desk starts at Windows sign-in (owner's OK) | real: after a restart the phone link works |

**Definition of done:** R1-R15 ●, the owner used it from the phone, REVIEW.md with no High finding.

## 3. Plan

```mermaid
flowchart LR
  A["phone.py, guard.py, __main__ --phone"] --> CA{{R1 R2 R3}}
  B["phone.js / phone.css"] --> CB{{R4}}
  C["status.py, feature.js / css, home.js, config.py"] --> CC{{R5 R6 R7 R8}}
  D["views.py, readers.py, arch/"] --> CD{{R9 R10 R11 R13}}
  E["agent_context.py, agent_session.py"] --> CE{{R12}}
  F["first pass, Task Scheduler"] --> CF{{R14 R15}}
```

## 3a. Architecture

```mermaid
flowchart LR
  PH["Phone"] -- "HTTPS, tailnet" --> TS["tailscale serve"] -- "HTTP 127.0.0.1" --> G["guard"]
  G --> ST["/api/status"] --> SJ[".desk/status/*.json"]
  G --> NAV["/api/nav (views reader)"] --> VY["arch/views.yaml"]
  AG["Claude (desk chat)"] -- "system prompt + conventions" --> SJ & VY
  CI["GitHub Actions"] -- "views check, pytest" --> VY
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class LocalOnly {
    ✎ remote_hosts
    ✎ remote_logins
    ✎ refusal(scope)
  }
  class StatusStore {
    ✚ ids()
    ✚ load(fid)
    ✚ answers(fid)
    ✚ answer(fid, decision, choice, note)
  }
  class FeatureStatus {
    ✚ title
    ✚ step
    ✚ next
    ✚ decisions
  }
  class ViewsIndex {
    ✚ modules
    ✚ views
    ✚ load(root)
    ✚ save(root)
  }
  class AgentSession {
    ✎ append_prompt
    ✎ options()
  }
  StatusStore --> FeatureStatus
  style LocalOnly fill:#FFF1D6,stroke:#C98A1B
  style AgentSession fill:#FFF1D6,stroke:#C98A1B
  style StatusStore fill:#E3F3E5,stroke:#3E8A4B
  style FeatureStatus fill:#E3F3E5,stroke:#3E8A4B
  style ViewsIndex fill:#E3F3E5,stroke:#3E8A4B
```

## 4a. Code sketches

```python
# sketch, not final
def refusal(self, scope: dict) -> str:
    via_tailnet = bool(self.remote_hosts) and _in_tailnet(client)
    if hostname in self.remote_hosts:
        if login not in self.remote_logins: return "not your device"
```

```python
# sketch, not final
def stale_views(root: Path, index: ViewsIndex) -> Dict[str, str]:
    files = changed_since(root, view.checked)
    return {view.id: "stale: ..." if any module path changed else ""}
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| product_desk/phone.py | Tailnet | find the tailnet name, stable token, run tailscale serve | read_tailnet, stable_token, serve | host, login | ● |
| product_desk/status.py | StatusStore | read status files, write answers, API | ids, load, answers, answer | root, dir | ● |
| product_desk/views.py | ViewsIndex | views index, stale check, generate, stamp, CLI | load, save, stale_views, generate | modules, views | ● |
| product_desk/agent_context.py | – | the desk conventions for the agent | desk_context | – | ● |
| product_desk/static/phone.js | – | phone tabs | show, current | – | ● |
| product_desk/static/feature.js | – | feature pages, In flight cards | section, show | – | ● |
| arch/ | – | product-desk's own views | – | – | ● |
| .github/workflows/ci.yml | – | views check + tests on Windows | – | – | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| product_desk/routes/guard.py | LocalOnly | 127.0.0.1 only | + tailnet name with owner login | R1 R2 | ● |
| product_desk/prefs.py | Prefs | – | `phone: {hosts, logins}` | R1 | ● |
| product_desk/config.py | DeskConfig | – | `status_dir`, `lifecycle`, Views in the default navigator | R8 R11 | ● |
| product_desk/readers.py | ViewsReader | – | views reader | R11 | ● |
| product_desk/agent_session.py | AgentSession.options | no system prompt | Claude Code preset + desk conventions | R12 | ● |
| product_desk/static/home.js | render | – | In flight cards | R7 | ● |

## Decisions, risks, non-goals
- Decisions: see `arch/adr/README.md` (0001-0007).
- Risk: the PC must be on; the phone shows nothing when it is off (phase 3 cloud copy).
- Risk: switching the desk chat to Claude Code's system prompt changes how the agent answers (closer to the CLI).
- Non-goals: voice (spec-006), the loop (spec-007), the cloud copy (spec-008).
