# spec-009 — The owner's workspace: what needs you, timelines, feature views and opinions

**Status:** Built 2026-12-27 (R1-R12 ●) · owner's mock answers r1-r6, 2026-12-26 · mock: claude.ai artifact "Desk Redesign Mock"

## 1. Objective
The owner opens the desk and sees, per project, what is left and what waits for them, can always go back, and
sees every feature through its views and the personas' opinions, with a one-tap way to give feedback.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | The desk opens on the projects (owner r1): per project, what needs the owner, features in flight, steps left, now and last. A project opens its timeline: needs you, in flight, coming up, done by day (git, history, screenshots) | `tests/test_workspace.py::test_timeline_has_in_flight_upcoming_and_past_by_day`, `tests/e2e/test_workspace_e2e.py::test_projects_timeline_feature_and_back` |
| R2 | ● | "Needs you" lists open decisions, "you" steps due now (decision, look, try, merge, stuck, approve PRD; owner r2) and chat approvals, across projects, on top of the navigator and as the phone's Needs you tab with a count | `tests/test_workspace.py::test_notices_are_open_decisions_and_you_steps_due_now`, `::test_ask_kind_guesses_from_words`, `tests/e2e/test_phone_e2e.py::test_chat_tab_badge_when_approval_waits` |
| R3 | ● | Every screen has an address, a Back button and a breadcrumb trail; the browser's back works | `tests/e2e/test_workspace_e2e.py::test_projects_timeline_feature_and_back` |
| R4 | ● | Personas write their opinion of each feature by themselves when its stage changes (owner r3); `opinions: manual` turns it off; "Ask them again now" | `tests/test_workspace.py::test_runner_refreshes_due_feature_and_saves_each_opinion`, `::test_manual_opinions_never_run_by_themselves` |
| R5 | ● | Default personas: CEO, end user, product designer, architect, tester (QA), UI expert, data engineer (owner r4) | `tests/test_personas.py::test_default_roles_in_config` |
| R6 | ● | A feature has tabs: Summary, PRD, its views (own diagrams, plus the project views it changes with those boxes marked; owner r6), Screens, Opinions, Notes. PRD and views fall back to the PRD folder and `arch/views.yaml` | `tests/test_workspace.py::test_papers_fall_back_to_prd_folder_and_views_index`, `::test_listed_views_win_and_project_system_view_is_added` |
| R7 | ● | A quick note on any tab is saved for the feature and queued in the project's inbox (owner r5: notes and chat; notes on the Mock tab are mock comments) | `tests/test_workspace.py::test_note_saved_and_queued_in_the_inbox` |
| R8 | ● | "Chat about this feature" sends the next messages with the feature's id; the agent starts from its PRD, views, opinions and notes | `tests/test_workspace.py::test_feature_chat_message_starts_with_the_feature_context`, `tests/e2e/test_workspace_e2e.py::test_chat_about_a_feature_sends_its_id` |
| R9 | ● | Decisions show their guide page first (owner rule 2026-12-26); a decision without one says so | `tests/e2e/test_workspace_e2e.py::test_projects_timeline_feature_and_back` |
| R11 | ● | A feature opens as a decision brief: the ask, numbers, problem and background (linked to the architecture), one readable key chart, decisions with implications, personas at a glance, impact, risks, dive deeper; PRD fills it until the agent writes `brief` (owner 2026-12-27) | `tests/test_workspace.py::test_brief_filled_from_prd_until_the_agent_writes_one`, `tests/e2e/test_workspace_e2e.py::test_projects_timeline_feature_and_back` |
| R12 | ● | Full width on the PC; diagrams start readable with Fit / − / 100% / + | real: brief screenshots at 1500 px |
| R10 | ● | A malformed view, shot or event in a status file is dropped, not the whole page; views may be links (`href`) | `tests/test_workspace.py::test_link_views_kept_and_bad_entries_dropped` |

**Definition of done:** R1-R12 ●, the owner used it from the phone and the PC.

## 3. Plan

```mermaid
flowchart LR
  A["workspace.py: notices, timeline, papers,<br/>opinions, notes, feature context"] --> CA{{R1 R2 R4 R6 R7 R8}}
  B["workspace.js / css: router, crumbs,<br/>needs you, screens, tabs"] --> CB{{R1 R2 R3 R6 R9}}
  C["status.py: views, shots, history, ask"] --> CC{{R6 R10}}
  D["personas/*.md, config.py"] --> CD{{R5}}
  E["routes/chat.py: about"] --> CE{{R8}}
```

## 3a. Architecture
See `arch/subsystems/workspace.md` (screens, data sources, routes) and `arch/data/files.md` (new files).

## 4. Class diagram

```mermaid
classDiagram
  class FeatureStatus { prd; views: FeatureView[]; shots: Shot[]; history: Event[]; next: NextStep[] }
  class FeatureView { kind; title; file; href; new; highlight[] }
  class NextStep { who; what; when; ask }
  class OpinionRunner { due(project); refresh(project, fid); tick(); loop(every_s) }
  class OpinionStore { all(fid); put(fid, role, opinion); stale(fid, step, roles) }
  class NoteStore { all(fid); add(fid, text, about) }
  FeatureStatus *-- FeatureView
  FeatureStatus *-- NextStep
  OpinionRunner --> OpinionStore
  OpinionRunner --> PersonaService
```

Data contract additions to `.desk/status/<id>.json`: `prd`, `views [{kind, title|label, file | href, new, highlight}]`,
`shots [{file, caption, at}]`, `history [{at, what}]`, `next[].ask`. The desk writes `.desk/opinions/<id>.json`
and `.desk/notes/<id>.json`. Full schema: `arch/contracts/status.md` (generated).

## 4a. Code sketches

```python
def notices(registry) -> List[Notice]:        # open decisions + "you" steps due now + chat approvals
def timeline(registry, project) -> Timeline:  # in flight, upcoming, past by day (git + history + shots)
def feature_papers(project, status, fid):     # PRD and views, with fallbacks
def feature_context(project, fid) -> str:     # first lines of a feature chat message
```

## 5. New files
`product_desk/workspace.py`, `static/workspace.js`, `static/workspace.css`, `personas/{user,qa,ui-expert,data-engineer}.md`,
`tests/test_workspace.py`, `tests/e2e/test_workspace_e2e.py`, `arch/subsystems/workspace.md`.

## 6. Modified files
`status.py`, `config.py` (personas, `opinions`), `personas.py` (labels), `app.py`, `__main__.py`, `routes/chat.py`,
`agent_context.py`, `static/desk.js` (embed, switch, about, marked boxes), `feature.js` (inside tabs, guide link),
`phone.js` (Projects / Needs you / Chat), `index.html`; tests updated for the new start screen and seven personas.

## Decisions, risks, non-goals
- Opinions cost subscription usage: at most one feature per 2 minutes, $2 cap per refresh.
- Agents in other sessions must fill `prd`, `views`, `shots`, `history`; until then the fallbacks show the PRD and project views.
- Not yet: pins on a mock (notes stand in), a feature's own class/test views generated automatically.
