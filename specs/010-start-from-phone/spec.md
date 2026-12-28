# spec-010 — Start and ship an app from the phone

**Status:** In Progress · owner: "just get it shipped already" (2026-12-28): "do whatever you need; have 10 people try it; develop 3 simple apps and verify you can"

## 1. Objective
From the phone, the owner starts a new app in one step (name + what it should do), Claude builds it in the chat,
and "Open app" shows the result through the same Tailscale address. Then the owner keeps changing it by chatting.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | "+ New app" on the Projects screen: name and idea; it makes a folder under the apps root, a git repo with a first commit, a desk.yaml with `app:` and a CLAUDE.md that asks for a plain phone-friendly web app | `tests/test_starter.py::test_new_project_makes_repo_desk_yaml_and_selects_it` |
| R2 | ● | A taken name or a name with no letter or digit gets a plain error, nothing is overwritten | `tests/test_starter.py::test_new_project_refuses_a_taken_name_and_a_blank_one` |
| R3 | ● | The idea goes to the chat as the first message and the Chat tab opens; Claude starts at once | real: Tip Splitter built from the phone layout in 91 s, 4 approvals |
| R4 | ● | "Open app ↗" on a project page whose desk.yaml has `app:` opens `/app/<id>/` in a new tab; files of the app folder only, never dot files or anything outside it | `tests/test_starter.py::test_open_app_serves_index_and_files_but_never_dot_files`, `::test_project_without_app_has_nothing_to_open` |
| R5 | ● | A project's desk.yaml may set `permission_mode` (default / acceptEdits / plan, never bypass); new apps use acceptEdits so file edits don't need a tap, shell commands still ask | `tests/test_starter.py::test_project_permission_mode_wins_over_prefs` |
| R6 | ● | "💬 Chat" on every project page opens the project's chat (the Chat tab on a phone) | real: owner run on 390 px |
| R7 | ● | `PRODUCT_DESK_HOME` and `PRODUCT_DESK_APPS` move the desk's own files and the apps root, so a test copy never shares the owner's prefs, bot or apps | real: test desk on port 8790 with its own home |
| R8 | ◐ | Three simple apps built end to end through the desk at phone size, each opened and checked | real: see updates.md |
| R9 | ◐ | Ten testers (personas) used it at the same time; every blocker and major finding fixed or listed | real: see updates.md |

**Definition of done:** R1-R9 ●, all tests pass, the owner's live desk restarted with it and reached from the phone link.

## 3. Plan

```mermaid
flowchart TB
  A["starter.py: create_project, starter_router<br/>config.py: AppSpec, permission_mode"] --> B["workspace.js: + New app card, Open app, Chat<br/>desk.js: DeskChat.send, reloadProjects"]
  B --> C["tests/test_starter.py"] --> D{{"R1 R2 R4 R5"}}
  B --> E["test desk on 8790: owner script at 390 px builds 3 apps"] --> F{{"R3 R6 R7 R8"}}
  E --> G["10 tester agents, findings fixed"] --> H{{"R9"}}
```

## 3a. Architecture

```mermaid
flowchart LR
  PH["Phone page"] -- "POST /api/projects/new (HTTPS via tailscale serve)" --> SRV["Desk server"]
  SRV -- "mkdir, git init, desk.yaml, CLAUDE.md (files, subprocess)" --> APP[("D:/desk-apps/name")]
  PH -- "WebSocket: first prompt = the idea" --> SRV
  SRV -- "Agent SDK, acceptEdits" --> AG["Claude Code"] -- "writes index.html, commits" --> APP
  PH -- "GET /app/id/ (same address)" --> SRV -- "FileResponse, no dot files" --> APP
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class starter {
    ✚ create_project(root, name, idea) Path
    ✚ slug(name) str
    ✚ apps_root() Path
    ✚ starter_router(registry, root) APIRouter
  }
  class NewProject {
    <<API>>
    ✚ name: str
    ✚ idea: str
  }
  class DeskConfig {
    ✎ app: AppSpec?
    ✎ permission_mode: str?
  }
  class AppSpec {
    ✚ dir: str
  }
  class ProjectOut {
    <<API>>
    ✎ app: str?
  }
  class workspace_js {
    <<page>>
    ✚ newProjectCard()
    ✚ openChat()
    ✚ appOf(pid)
  }
  starter --> NewProject
  DeskConfig --> AppSpec
  style starter fill:#E3F3E5,stroke:#3E8A4B
  style NewProject fill:#E3F3E5,stroke:#3E8A4B
  style AppSpec fill:#E3F3E5,stroke:#3E8A4B
  style DeskConfig fill:#FFF1D6,stroke:#C98A1B
  style ProjectOut fill:#FFF1D6,stroke:#C98A1B
  style workspace_js fill:#FFF1D6,stroke:#C98A1B
```

## 4a. Code sketches

```python
# sketch, not final
def create_project(root: Path, name: str, idea: str = "") -> Path:
    folder = root / slug(name)            # refuses a taken name
    ...                                   # .desk/desk.yaml (app, acceptEdits), CLAUDE.md, git init + first commit
    return folder
```

```python
# sketch, not final
def _app_file(base: Path, rel: str) -> Optional[Path]:
    """None for dot files, '..' or anything resolving outside base; a folder means its index.html."""
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `product_desk/starter.py` | `NewProject` | make a new app project; serve its files | `create_project`, `slug`, `apps_root`, `starter_router` | `DESK_YAML`, `CLAUDE_MD` | ● |
| `tests/test_starter.py` | – | R1, R2, R4, R5 | 5 tests | – | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `product_desk/config.py` | `DeskConfig` | no app, global permission mode | `app:`, `permission_mode:` | R4, R5 | ● |
| `product_desk/app.py` | `create_app`, `make_session` | prefs mode only | project mode wins; starter router; `apps_dir` | R1, R5 | ● |
| `product_desk/routes/projects.py` | `ProjectOut` | – | `app` URL | R4 | ● |
| `product_desk/prefs.py`, `phone.py` | `DEFAULT_PATH`, `SECRETS` | `~/.product_desk` | `PRODUCT_DESK_HOME` first | R7 | ● |
| `product_desk/static/workspace.js` | `renderProjects`, `renderProject` | – | + New app card; Open app, Chat buttons | R1, R3, R4, R6 | ● |
| `product_desk/static/desk.js` | `DeskChat`, `DeskDoc.reloadProjects` | – | first message once the socket opens | R3 | ● |

## Decisions (taken, reversible)
- Apps root `D:\desk-apps` (else `~/desk-apps`): outside every existing repo, easy to find.
- New apps are plain static web apps so "Open app" needs no server per app. An app that needs a server is a later spec.
- acceptEdits for new apps only; existing projects keep the owner's prefs mode.
- Tailscale stays the phone path (owner, 2026-12-28).

## Risks
- A built app runs on the desk's own origin, so its JavaScript could call the desk's API. The agent writes those pages for the owner; see REVIEW.md for the tester's finding and what was done.
