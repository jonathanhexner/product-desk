# spec-002 — Personas, feedback and code review on the desk

**Status:** In Progress (approved by the owner 2026-12-18; W1-W3 built, 3.5 checked on sim-bench 2026-12-18; open: R5 / R7 / R10 / R11 parts, REVIEW.md) · **Created:** 2026-11-28 · **Roadmap:** Stage 2 · **Depends on:** spec-001 W3 (chat, approvals) · **Brief:** [brief.html](brief.html) · **Origin:** owner asks, 2026-11-28

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

Each role (CEO, eng lead, architect, app designer, product designer) is a markdown file the owner can ask for an opinion on any document or section.
Like / Dislike / Question buttons on every section, mock region and review finding feed one `feedback.md` per spec that the agent reads when revising.
A Code review button runs the project's `/code-review` (sim-bench's standard) and lets the owner accept, waive or fix each finding; High findings block `Implemented`.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | Five default personas ship as Claude Code subagent files in `product_desk/personas/*.md` (ceo, eng-lead, architect, app-designer, product-designer), each with role, what it checks, and answer style (verdict Like / Concerns / Block first) | `tests/test_personas.py::test_defaults_are_valid_agents` |
| R2 | ● | A project's own `.claude/agents/<name>.md` overrides the default; `desk.yaml` `personas:` maps role → agent name + brief anchor; a bad mapping gives a plain error naming the key | `tests/test_personas.py::test_project_agent_overrides_default`, `tests/test_config.py::test_bad_persona_is_named` |
| R3 | ● | "Ask &lt;persona&gt;" on a document or a section sends one agent turn using that subagent, with the file and section as context; the answer shows in chat tagged with the persona | `tests/test_personas.py::test_ask_names_target_and_agent`; real: ask the architect about spec-001 §3a |
| R4 | ● | "Ask all" returns one short view per persona, shown side by side; it stops when the cost cap is reached | `tests/test_personas.py::test_ask_all_one_view_each`, `::test_ask_all_stops_at_cap` |
| R5 | ◐ | Like / Dislike / Question buttons on every `##`/`###` section of a document, every mock region marked `data-feedback`, and every review finding | Playwright `tests/e2e/test_feedback_e2e.py::test_buttons_on_each_section` |
| R6 | ● | Each entry is appended to `specs/NNN-x/feedback.md`: date, target (`file#anchor`), kind, text; append-only; ASCII-safe on Windows | `tests/test_feedback.py::test_entry_appended`, `::test_format_roundtrip` |
| R7 | ◐ | A Question can be sent to a persona; its answer is appended under the entry; the navigator lists open questions per spec | `tests/test_feedback.py::test_answer_appended`; `tests/test_readers.py::test_feedback_reader_open_only` |
| R8 | ● | When the agent revises a spec, `feedback.md` is named in the prompt and entries it acted on are marked `done` with what changed | `tests/test_feedback.py::test_revise_prompt_includes_feedback` |
| R9 | ● | The Code review action runs the project's `/code-review`; the resulting `REVIEW.md` opens in the document pane | `tests/test_review.py::test_action_runs_project_command`; real (2026-12-18): the CLI ran the project's own `.claude/commands/code-review.md`, REVIEW.md written, panel read it |
| R10 | ◐ | `REVIEW.md` findings are read into a table: id, severity, finding, evidence, status (sim-bench REVIEW.md format, plus Part 4 persona views) | `tests/test_review.py::test_parse_findings_table` (fixture copied from a sim-bench REVIEW.md); `::test_parse_sectioned_review_with_inline_tags` (per-section layout, 2026-12-18); Part 4 persona views not read yet |
| R11 | ◐ | Each finding has Accept / Waive / Fix now / Ask persona; Waive needs a reason; the decision is written back to REVIEW.md's status column | `tests/test_review.py::test_waive_needs_reason`, `::test_decision_written_back` |
| R12 | ● | While a High finding (a checklist `fail`) is open and not waived, the desk refuses to set the spec's Status to `Implemented` | `tests/test_review.py::test_high_blocks_implemented` |
| R13 | ● | PRD check: a spec missing any of the eight sections (incl. `3a. Architecture`, `4a. Code sketches`) is flagged in the navigator | `tests/test_prd_check.py::test_missing_architecture_flagged` |
| R14 | ● | This repo carries the review standard: `docs/CODE_REVIEW_CHECKLIST.md` and `.claude/commands/code-review.md`, adapted from sim-bench | `tests/test_repo_docs.py::test_review_standard_present` |
| R15 | ● | Generic: no project names in the new code; sim-bench uses personas, feedback and review with only its `desk.yaml` | `tests/test_generic.py::test_no_project_names_in_package`; real: a sim-bench review shown on the desk; real (2026-12-18): persona, feedback and `/code-review` on a copy of sim-bench with only its desk.yaml |

**Definition of done:** every row ● with evidence in updates.md; `/code-review` → REVIEW.md with no High finding; `prd_lint.py` passes; brief.html agrees with this spec.

## 3. Plan

```mermaid
flowchart TD
  S1["<b>● W1 Personas</b><br/><i>product_desk/personas.py, personas/*.md; config.py</i>"] --> C1{{"check R1 R2 R3 R4"}}
  C1 --> S2["<b>◐ W2 Feedback</b><br/><i>product_desk/feedback.py; readers.py; static/desk.js</i>"] --> C2{{"check R5 R6 R7 R8"}}
  C2 --> S3["<b>◐ W3 Code review</b><br/><i>product_desk/review.py, prd_check.py; docs/CODE_REVIEW_CHECKLIST.md</i>"] --> C3{{"check R9 R10 R11 R12 R13 R14"}}
  C3 --> S4["<b>◐ W4 Close-out</b><br/><i>real check on sim-bench, Playwright e2e, /code-review</i>"] --> C4{{"check R15"}}
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S4 todo
  class S1,S2,S3 done
  classDef done fill:#E3F3E5,stroke:#3E8A4B,color:#1B1714
  class C1,C2,C3,C4 check
```

## 3a. Architecture

New parts (green) plug into spec-001's desk; nothing leaves the PC except agent turns.

```mermaid
flowchart LR
  Page["Desk page<br/>Ask persona · Like / Dislike / Question · finding buttons"] <-->|"HTTP + WebSocket"| App["FastAPI app"]
  App --> PS["PersonaService<br/><i>personas.py</i>"]
  PS --> PR["PersonaRegistry<br/>project .claude/agents first,<br/>then product_desk/personas"]
  PS --> Sess["AgentSession (spec-001)"]
  App --> FS["FeedbackStore<br/><i>feedback.py</i>"]
  FS --> FB[("specs/NNN-x/feedback.md")]
  App --> RS["ReviewService<br/><i>review.py</i>"]
  RS --> Sess
  RS --> RV[("specs/NNN-x/REVIEW.md")]
  App --> PC["PrdChecker<br/><i>prd_check.py</i>"]
  PC --> SP[("specs/*/spec.md")]
  Sess --> CLI["Claude Code CLI subprocess<br/>/code-review, subagents"]
  style PS fill:#E3F3E5,stroke:#3E8A4B
  style PR fill:#E3F3E5,stroke:#3E8A4B
  style FS fill:#E3F3E5,stroke:#3E8A4B
  style RS fill:#E3F3E5,stroke:#3E8A4B
  style PC fill:#E3F3E5,stroke:#3E8A4B
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class DeskRoutes {
    <<API>>
    ✚ POST /api/ask
    ✚ POST /api/ask_all
    ✚ POST /api/feedback
    ✚ GET /api/review
    ✚ POST /api/review/finding_id
  }
  class DeskPage {
    <<page>>
    ✚ ask persona menu
    ✚ feedback buttons per section
    ✚ findings table
  }
  class DeskConfig {
    ✚ personas: Dict~str, PersonaRef~
  }
  class Persona {
    ✚ role: str
    ✚ agent_name: str
    ✚ anchor: str
    ✚ source: Path
  }
  class PersonaRegistry {
    ✚ project_root: Path
    ✚ load(config) List~Persona~
    ✚ get(role) Persona
  }
  class PersonaService {
    ✚ registry: PersonaRegistry
    ✚ cost_cap_usd: float
    ✚ ask(role, target, question) str
    ✚ ask_all(target, question) Dict
  }
  class FeedbackEntry {
    ✚ date: str
    ✚ target: str
    ✚ kind: str
    ✚ text: str
    ✚ answer: str
    ✚ done: bool
  }
  class FeedbackStore {
    ✚ spec_dir: Path
    ✚ append(entry)
    ✚ entries() List~FeedbackEntry~
    ✚ open_questions() List~FeedbackEntry~
    ✚ add_answer(index, answer)
  }
  class Finding {
    ✚ id: str
    ✚ severity: str
    ✚ text: str
    ✚ evidence: str
    ✚ status: str
  }
  class ReviewService {
    ✚ run(spec_dir)
    ✚ findings(spec_dir) List~Finding~
    ✚ decide(finding_id, decision, reason)
    ✚ can_implement(spec_dir) bool
  }
  class PrdChecker {
    ✚ SECTIONS: tuple
    ✚ check(spec_md) List~str~
  }
  class AgentSession {
    <<spec-001>>
  }
  DeskPage --> DeskRoutes
  DeskRoutes --> PersonaService
  DeskRoutes --> FeedbackStore
  DeskRoutes --> ReviewService
  DeskRoutes --> PrdChecker
  PersonaService --> PersonaRegistry
  PersonaRegistry --> DeskConfig
  PersonaRegistry --> Persona
  PersonaService --> AgentSession
  FeedbackStore --> FeedbackEntry
  ReviewService --> Finding
  ReviewService --> AgentSession
  style DeskRoutes fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style DeskPage fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style DeskConfig fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style AgentSession fill:#F1F1EF,stroke:#A89F92,stroke-width:1px
  style Persona fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PersonaRegistry fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PersonaService fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style FeedbackEntry fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style FeedbackStore fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style Finding fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ReviewService fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PrdChecker fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
```

`AgentSession` is spec-001's class, unchanged, shown for context. `DeskRoutes`, `DeskPage` and `DeskConfig` are planned in spec-001 and gain members here.

## 4a. Code sketches

Sketch, not final.

**Asking a persona** (R3): the turn names the subagent and the target; the answer is tagged in chat.

```python
async def ask(self, role: str, target: str, question: str) -> str:
    persona = self.registry.get(role)
    prompt = (f"Use the {persona.agent_name} subagent. Target: {target}. "
              f"Question from the owner: {question}. Read the target first; answer as the subagent says.")
    return await self.session.send(prompt, tag=persona.role)
```

**A feedback.md entry** (R6, R7), written by `FeedbackStore.append` and `add_answer`:

```python
ENTRY = """### {date} · {kind} · {target}
{text}
{answer_block}Status: {status}
"""
# answer_block, when a persona answered:  "> **architect:** Polling is outbound only, so ...\n"
```

**The Implemented gate** (R12):

```python
def can_implement(self, spec_dir: Path) -> bool:
    return not any(f.severity == "High" and f.status not in {"Fixed", "Waived"}
                   for f in self.findings(spec_dir))
```

## 5. New files

All <span class="tag new">NEW</span>. Paths are relative to the `product-desk` repo root.

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `product_desk/personas/*.md` | — | Five default persona subagents (ceo, eng-lead, architect, app-designer, product-designer), started from this repo's `.claude/agents/` | — | — | ● |
| `product_desk/personas.py` | `Persona`, `PersonaRegistry`, `PersonaService` | Find each role's agent file (project first, then default); ask one or all personas | `load`, `get`, `ask`, `ask_all` | `registry`, `cost_cap_usd` | ● (`ask_all` is `run` over all personas) |
| `product_desk/personas_api.py` | `personas_router` | `GET /api/personas`, `POST /api/personas/ask`, `/ask_all`, `/stop`; answers as `persona_*` socket events | — | — | ● |
| `product_desk/static/personas.js`, `personas.css` | page | Persona picker in the composer, answer cards side by side in the chat | — | — | ● |
| `product_desk/feedback.py` | `FeedbackEntry`, `FeedbackStore` | Append, read, answer and remove entries in the `feedback.md` next to a document; the `/api/feedback` routes | `append`, `entries`, `open_questions`, `add_answer`, `remove` | `path` | ● |
| `product_desk/review.py` | `Finding`, `ReviewService` | Run `/code-review`, read REVIEW.md findings, write decisions back, the Implemented gate | `run`, `findings`, `decide`, `can_implement` | — | ● |
| `product_desk/prd_check.py` | `PrdChecker` | Flag a spec missing any of the eight PRD sections | `check` | `SECTIONS` | ● |

## 6. Modified files

All <span class="tag chg">CHANGED</span>. Files that exist in this repo today.

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `docs/CODE_REVIEW_CHECKLIST.md` | — | adapted from sim-bench (2026-11-28) | checked by a test; persona views part kept in step | R14 | ○ |
| `.claude/commands/code-review.md` | — | `/code-review` for this repo | run by the desk's Code review action | R9 R14 | ○ |

## 6a. Changes to files spec-001 plans

These files don't exist yet; spec-001 creates them and this spec extends them.

| File | Class / function | In spec-001 | After this spec | Req | Status |
|---|---|---|---|---|---|
| `product_desk/config.py` | `DeskConfig` | navigator, render, roles, actions | ✚ `personas` map with validation | R2 | ● |
| `product_desk/readers.py` | readers | four readers | ✚ `feedback` reader (open questions) | R7 | ○ |
| `product_desk/app.py` | `DeskRoutes` | spec-001 routes | ✚ ask, ask_all, feedback, review routes | R3 R4 R6 R9 R11 | ○ |
| `product_desk/static/desk.js` | page | three panes, chat | ✚ Ask menu, feedback buttons, findings table | R3 R5 R11 | ○ |
| `examples/sim-bench.desk.yaml` | — | spec-001 config | ✚ `personas:` block | R15 | ○ |

## Decisions, risks, non-goals

- **Decision:** a persona is a plain Claude Code subagent file, so it also works from the terminal ("ask the architect about X"), not only on the desk.
- **Decision:** feedback lives next to the spec it is about, as markdown, so the agent and the owner read the same file.
- **Decision:** the review standard is sim-bench's checklist and REVIEW.md layout (Part 1 how it works, Part 2 findings by severity, Part 3 verdict) plus Part 4 persona views; any `fail` blocks `Implemented`.
- **Risk:** "Ask all" costs five turns. Mitigation: short answers by design, a cost cap (R4).
- **Risk:** personas agreeing with each other by default. Mitigation: each persona file names what it checks and must give a verdict first.
- **Decision (2026-11-28, provisional: "let's try and see"):** `feedback.md` is committed to git with the spec, so its history is kept.
- **Decision (2026-11-28, provisional):** personas may read the whole repo, read-only (`Read, Grep, Glob`).
- **Decision (2026-11-28, provisional):** "Ask all" stops at $1.00 per click; revisit after the Stage 1 week with real costs.
- **Non-goals:** personas never edit files (read-only tools); no voting or scoring between personas; no review of other people's GitHub PRs.
