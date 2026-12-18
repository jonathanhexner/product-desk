# spec-003 — Ask and edit from the page

**Status:** Code Review (built 2026-12-04; synced with Stage 2 and spec-002 2026-12-18, review items L1 L3 L4 L5 fixed; waiting for the owner's own try) · **Created:** 2026-12-04 · **Roadmap:** Stage 1 add-on (before Stage 2) · **Depends on:** spec-001 W3 (chat, approvals, live refresh) · **Brief:** [brief.html](brief.html) · **Origin:** owner ask, 2026-12-04 ("click any element to ask questions, and potentially edit"; "build a quick prototype we can try on our projects")

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

In the desk's document pane, the owner turns on **Ask mode**, clicks any part of a document (a heading, a paragraph, a table row, a box in a diagram) and asks the agent about it or asks for a change.
The desk names the exact target in the prompt; edits go through the usual Approve / Deny and the document refreshes itself.
Works for every project's documents without changing them.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | An **Ask** toggle on the document bar turns Ask mode on and off; off by default; Esc turns it off; while off, clicks in the document behave as before (links, tabs, buttons) | `tests/e2e/test_ask_e2e.py::test_off_leaves_clicks_alone`, `::test_esc_leaves_ask_mode` |
| R2 | ● | In Ask mode, the element under the pointer is outlined; a click picks it and does not follow links or press buttons | `tests/e2e/test_ask_e2e.py::test_click_picks_not_follows` |
| R3 | ● | The picked target is described as: file, nearest heading (text and anchor), element kind, its visible text (first 200 characters); for a box in a diagram (SVG, mermaid) the box's label | `tests/e2e/test_ask_e2e.py::test_target_names_section_and_node` |
| R4 | ● | Works for every document the pane shows: project HTML (as is or rendered from `.md`) and in-browser markdown. The desk adds the picker script when it serves the document; files on disk are not changed | `tests/test_ask.py::test_bridge_injected_into_html`, `::test_file_on_disk_unchanged`; `tests/e2e/test_ask_e2e.py::test_markdown_document_pickable` |
| R5 | ● | The desk accepts a pick only from the document frame it shows; a pick only fills the "About" chip above the chat box; nothing is sent until the owner presses **Ask** or **Edit** | `tests/e2e/test_ask_e2e.py::test_message_from_other_window_ignored`, `::test_pick_does_not_send` |
| R6 | ● | **Ask** sends one agent turn whose prompt names the file, section and target and holds the owner's question; the answer shows in the chat as usual | `tests/test_ask.py::test_ask_prompt_names_target`; `tests/test_chat_app.py::test_ask_message_starts_turn` |
| R7 | ◐ | **Edit** sends a turn that asks for the change and names the file to edit: the `.md` source when the shown HTML was rendered from it, else the file itself; the change goes through Approve / Deny; the document refreshes afterwards (spec-001 R6) | `tests/test_ask.py::test_edit_prompt_names_source_md`; real: edit a heading of a sim-bench spec from the page, approve, see it refresh |
| R8 | ● | The target text sent to the agent is plain text, limited in length, and quoted as document content (not as instructions) | `tests/test_ask.py::test_target_text_is_quoted_and_capped` |
| R9 | ◐ | Generic: no project names in the new code; works on sim-bench and on product-desk documents | `tests/test_generic.py::test_no_project_names_in_package`; real: a sim-bench brief and product-desk `docs/roadmap.html`, one Ask and one Edit each |

R7 and R9 are ◐. Their automated tests pass, and the real agent ran 5 checks: Asks on sim-bench and product-desk documents, and Edits on copies of a sim-bench spec and of `docs/roadmap.html` (updates.md). The Edits used copies so the repos were not changed. Still open: the owner's own try on the real repos. Sim-bench has no brief.html, and `docs/roadmap.html` shows in the navigator only with a `.desk/desk.yaml` entry.

**Definition of done:** every row ● with evidence in updates.md; full suite green on Windows; `/code-review` → REVIEW.md with no High finding; `prd_lint.py` passes; brief.html agrees with this spec.

## 3. Plan

One step, about a day (estimate).

```mermaid
flowchart TD
  S1["<b>● T1-T2 Picker script and injection</b><br/><i>product_desk/static/ask_bridge.js; product_desk/ask.py; app.py raw_document</i>"] --> C1{{"check R2 R3 R4"}}
  C1 --> S2["<b>● T3-T4 Ask mode, chip, Ask / Edit</b><br/><i>static/desk.js, index.html; app.py handle; ask.py build_prompt</i>"] --> C2{{"check R1 R5 R6 R7 R8"}}
  C2 --> S3["<b>◐ T5-T6 Tests, real check on two projects</b><br/><i>tests/test_ask.py, tests/e2e/test_ask_e2e.py</i>"] --> C3{{"check R9"}}
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  classDef done fill:#E3F3E5,stroke:#3E8A4B,color:#1B1714
  class S1,S2 done
  class S3 todo
  class C1,C2,C3 check
```

## 3a. Architecture

New parts (green) sit between the document frame and the chat that spec-001 built. Nothing new leaves the PC.

```mermaid
flowchart LR
  Doc["Document frame (sandboxed)<br/>project HTML or markdown<br/>+ ask_bridge.js"] -->|"postMessage: picked target"| Page["Desk page<br/><i>desk.js</i>: Ask toggle, About chip"]
  Page -->|"Ask mode on / off (postMessage)"| Doc
  Page <-->|"WebSocket: ask message"| App["Desk server<br/><i>app.py</i>"]
  App --> Ask["build_prompt<br/><i>ask.py</i>"]
  Ask --> Sess["AgentSession (spec-001)"]
  Sess --> CLI["Claude Code CLI subprocess"]
  CLI -->|"edits, after Approve"| Files[("project files")]
  Files --> Watch["FileWatcher (spec-001)"] -->|"WebSocket: changed"| Page
  App -->|"HTTP: document + injected script"| Doc
  style Doc fill:#FFF1D6,stroke:#C98A1B
  style Page fill:#FFF1D6,stroke:#C98A1B
  style App fill:#FFF1D6,stroke:#C98A1B
  style Ask fill:#E3F3E5,stroke:#3E8A4B
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class DeskRoutes {
    <<API>>
    ✎ GET /doc/pid/path adds the picker script to HTML
    ✎ WebSocket message type ask
    ✚ ask_prompt(project, msg) str
  }
  class DeskPage {
    <<page>>
    ✚ Ask toggle on the document bar
    ✚ About chip with Ask and Edit
    ✚ onFrameMessage(event)
  }
  class AskBridge {
    <<page>>
    ✚ setMode(on)
    ✚ describe(element) AskTarget
    ✚ outline(element)
  }
  class AskTarget {
    ✚ file: str
    ✚ source: str
    ✚ heading: str
    ✚ anchor: str
    ✚ kind: str
    ✚ text: str
    ✚ label: str
  }
  class AskModule {
    ✚ MAX_TEXT: int
    ✚ MAX_FIELD, MAX_PATH, MAX_WORDS: int
    ✚ KINDS: set
    ✚ bridge_script() str
    ✚ inject_bridge(html, script) str
    ✚ build_prompt(target, mode, words) str
  }
  class AgentSession {
    <<spec-001>>
  }
  DeskPage --> AskBridge
  AskBridge --> AskTarget
  DeskPage --> DeskRoutes
  DeskRoutes --> AskModule
  AskModule --> AskTarget
  DeskRoutes --> AgentSession
  style DeskRoutes fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style DeskPage fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style AskBridge fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AskTarget fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AskModule fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AgentSession fill:#F1F1EF,stroke:#A89F92,stroke-width:1px
```

`AgentSession` is spec-001's class, unchanged, shown for context. `AskModule` stands for the functions in `product_desk/ask.py`.

## 4a. Code sketches

Sketch, not final.

**The target the page sends** (R3, R8):

```python
class AskTarget(BaseModel):
    file: str                 # shown file, project-relative
    source: str = ""          # .md it was rendered from, if any (filled by the server)
    heading: str = ""         # nearest heading text
    anchor: str = ""          # its id, if any
    kind: str                 # "heading", "paragraph", "table row", "diagram box", ...
    text: str = ""            # visible text, capped at MAX_TEXT
    label: str = ""           # diagram box label
```

**The prompt** (R6, R7, R8): the target is quoted as content; the owner's words come last.

```python
def build_prompt(t: AskTarget, mode: Literal["ask", "edit"], words: str) -> str:
    where = f"{t.file}" + (f", section \"{t.heading}\" (#{t.anchor})" if t.heading else "")
    quoted = "\n".join("> " + line for line in t.text[:MAX_TEXT].splitlines())
    if mode == "ask":
        return f"Question about a {t.kind} in {where}. It reads:\n{quoted}\n\nQuestion: {words}"
    target_file = t.source or t.file
    return (f"Change a {t.kind} in {where}. It reads:\n{quoted}\n\n"
            f"Edit {target_file} (not a generated file). Change wanted: {words}")
```

**Adding the picker to a served HTML document** (R4): the file on disk is untouched.

```python
def inject_bridge(html: str, script: str) -> str:
    tag = f"<script>{script}</script>"
    i = html.lower().rfind("</body>")
    return html[:i] + tag + html[i:] if i >= 0 else html + tag
```

## 5. New files

All <span class="tag new">NEW</span>. Paths are relative to the `product-desk` repo root.

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `product_desk/ask.py` | `AskTarget` | Check the picked target (fixed list of kinds, capped fields, no unknown fields), add the picker to HTML, build the Ask / Edit prompt | `bridge_script`, `inject_bridge`, `build_prompt` | `MAX_TEXT`, `MAX_FIELD`, `MAX_PATH`, `MAX_WORDS`, `KINDS` | ● |
| `product_desk/static/ask_bridge.js` | `AskBridge` | Runs inside the document frame: outline on hover, pick on click or Enter, describe the target, post it to the desk | `setMode`, `describe`, `outline` | — | ● |
| `tests/test_ask.py` | — | Prompt text, quoting and cap, source `.md`, injection | — | — | ● |
| `tests/e2e/test_ask_e2e.py` | — | Ask mode in Chromium: toggle, pick, chip, frame check, markdown | — | — | ● |

## 6. Modified files

All <span class="tag chg">CHANGED</span>. Files that exist in this repo today.

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `product_desk/app.py` → `product_desk/routes/documents.py`, `product_desk/routes/chat.py` (moved 2026-12-18, L1) | `raw_document`, `handle`, ✚ `ask_prompt` | serves the file as is; socket takes prompt, approve, deny, stop, retry | HTML gets the picker script added; socket takes `ask` (target, mode, words); `ask_prompt` checks it against `AskTarget`, resolves the file inside the project and finds the `.md` source | R4 R6 R7 R8 | ● |
| `product_desk/static/desk.js` | `openDoc`, `markdownPage`, chat | opens documents; chat box | Ask toggle; frame message check; About chip (shows the described target) with Ask / Edit; picker in markdown pages | R1 R2 R3 R5 R6 | ● |
| `product_desk/static/index.html` | page styles | three panes | styles for the toggle, outline note and chip | R1 R5 | ● |
| `tests/test_generic.py` | `test_no_project_names_in_package` | checks `product_desk/` for project names | also covers `ask.py` and `ask_bridge.js` | R9 | ● |
| `tests/test_chat_app.py` | — | chat over the socket | ✚ `ask` message starts a turn; ✚ an Ask turn can't edit (L5) | R6 | ● |
| `product_desk/permissions.py`, `agent_session.py` | `PermissionBroker.read_only`, ✚ `ask_turn_guard`; `AgentSession.send(read_only)` | an Ask turn asks before an edit, like any turn | Ask turns deny Edit / Write / MultiEdit / NotebookEdit without asking, also when the project's rules allow them (2026-12-18, L5) | R6 | ● |
| `product_desk/static/ask_bridge.js` | `ours`, ✚ `textOf` | — | the desk's feedback buttons work in Ask mode; a picked block's text leaves out the desk's buttons (2026-12-18, sync with spec-002) | R3 R4 | ● |

## Decisions, risks, non-goals

- **Decision:** a mode, not every click. With Ask off, documents behave exactly as today (brief tabs, links, mermaid).
- **Decision:** the desk adds the picker when serving; no project has to change its documents (R4, R9).
- **Decision:** the server builds the prompt (`ask.py`), so it is tested in Python and the page can't send a free-form "target" prompt around the chip.
- **Decision:** spec-002's "Ask persona on a section" (its R3) will reuse this picker instead of building its own.
- **Risk:** a document's own script could post a fake pick. Mitigation: it only fills the chip, which the owner reads before pressing Ask or Edit (R5); the text is quoted as content (R8); every tool use still needs Approve.
- **Risk:** rendered HTML loses the link to the exact `.md` line. Mitigation: the prompt names the heading and quotes the text; the agent finds it.
- **Non-goals:** selecting a text range (whole elements only); editing in place in the page; restoring the scroll position after a refresh; using the picker outside the desk (the roadmap page keeps its own copy-a-prompt panel for that).
