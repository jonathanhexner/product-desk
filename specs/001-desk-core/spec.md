# spec-001 — Desk core: product development for any project from a local web page

**Status:** Implemented (2026-12-18; [REVIEW](REVIEW.md) 0 open High, self-review; open: the owner's Telegram tap for R9) · **Created:** 2026-11-27 · **Roadmap:** Stage 1 (thin desk, W1-W3) then Stage 2 (full desk, W4-W7) · **Brief:** [brief.html](brief.html) · **Origin:** sim-bench spec-121, made generic (owner decision 2026-11-27) · **UI mock:** [canvas](https://claude.ai/artifact/UGoWStn6pFAZ2cpCgaFT9i) (private, 2026-11-28)

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

The owner picks a project and works on it from one browser page: navigator (roadmap, specs, issues, TODO) on the left, the document (PRD, brief, diagrams) in the middle, chat with Claude on the right.
The chat is the same Claude Code agent as the terminal, run through the Claude Agent SDK in that project's folder with its CLAUDE.md, skills and permission rules; one `.desk/desk.yaml` per project says what to show.
Thin first (W1-W3: navigator, live documents, chat with approvals), then sessions, actions, layouts and roles. Why now: the owner asked to replace the terminal (2026-11-27).

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | One command (`python -m product_desk [project]`) starts the desk on `127.0.0.1`; requests from any other address, with a foreign `Origin` or a wrong `Host` get 403, so other web pages in the owner's browser can't drive it; the WebSocket also needs a random per-launch token from the page URL | `tests/test_app.py::test_rejects_non_local_client`, `::test_foreign_origin_rejected`, `::test_ws_without_token_rejected`; real: `scripts/desk.bat` opens the page |
| R2 | ● | `<project>/.desk/desk.yaml` is read and checked against a schema; a bad file gives a plain error naming the file and the key; no file means defaults (README + `specs/*/spec.md`) | `tests/test_config.py::test_bad_key_is_named`, `::test_missing_config_uses_defaults` |
| R3 | ● | Four navigator readers: `md_table` (one table of a markdown file), `checkboxes` (open `[ ]` items), `md_headings` (headings, optional `open` filter), `spec_glob` (`specs/*/spec.md` with its Status line) | `tests/test_readers.py` (one test per reader on `tests/fixtures/sample_project/`) |
| R4 | ● | Project switcher: the owner adds projects by folder; switching changes navigator, documents and chat; each project has its own agent session and they never mix; a project with an approval waiting shows a badge in the switcher | `tests/test_projects.py::test_switch_keeps_sessions_apart`, `::test_pending_badge_other_project`; real (2026-12-18): a Write waiting in a second project showed as "scratch2 - 1 waiting" in the switcher |
| R5 | ● | The document pane shows `.html` as is and `.md` through the project's `render` command when set, else in-browser markdown with mermaid; a stale `.md` is rendered before it is shown; the render command runs without a shell and only after the owner OKs it once per project | `tests/test_documents.py::test_stale_markdown_uses_render_command`, `::test_markdown_without_render_command`, `::test_render_needs_first_use_ok` |
| R6 | ● | A file changed on disk refreshes the open document and navigator within 3 s; a change this session did not make is flagged (files the agent's Edit / Write tools touched count as its own; files changed during a Bash call show as "changed during the turn") | `tests/test_watcher.py::test_change_reported_within_3s`, `::test_bash_change_marked_during_turn`; Playwright `tests/e2e/test_desk_e2e.py::test_doc_refreshes_after_edit` |
| R7 | ● | The agent runs with `cwd` = the selected project and user + project + local settings loaded, so the owner's own skills and rules plus that project's CLAUDE.md, skills and slash commands work as in the CLI | `tests/test_agent_session.py::test_options_use_project`; real: ask "what does CLAUDE.md say first?" in two projects, get two different answers |
| R8 | ● | Replies stream as they are written; each tool call shows name, target and running / done / failed; each turn ends with its cost (`ResultMessage.total_cost_usd`) and an estimated context fill (usage tokens / the model's window, labelled "estimate") | `tests/test_agent_session.py::test_events_from_fake_client`, `::test_turn_summary_has_cost` |
| R9 | ◐ | Every tool call the CLI would ask about shows Approve / Deny on the page and, when a message channel is set up in prefs, in the owner's chat through the `MessageChannel` interface, Telegram the first one (buttons; the first answer wins; other chats are ignored); questions the agent asks (`AskUserQuestion`) show their options and plan approvals (`ExitPlanMode`) show the plan, answered the same way; no answer in 10 min means deny; the desk refuses `bypassPermissions` from config or prefs | `tests/test_permissions.py::test_timeout_denies`, `::test_bypass_mode_refused`, `::test_question_shows_options`, `::test_plan_approval`; `tests/test_channels.py::test_first_answer_wins` (fake channel), `tests/test_telegram.py::test_other_chat_ignored`; real: approve one edit from the phone |
| R10 | ● | Stop interrupts the running turn; the next prompt never shows the stopped turn's output | `tests/test_agent_session.py::test_interrupt_drains_old_output` |
| R11 | ● | Failures are plain messages with Retry: agent fails to start, sign-in missing, agent process dies mid-turn, project folder gone; no stack traces on the page; the agent signs in with the owner's subscription (an API key in the environment is removed), and the page warns if a session reports another credential source | `tests/test_app.py::test_agent_start_failure_message`, `::test_missing_project_message`; `tests/test_agent_session.py::test_api_key_removed_from_env`; real: session `init` reports `apiKeySource` = `none` |
| R12 | ● | Sessions are listed per project (an index: id, title, date; the SDK keeps the transcripts); after a restart the owner can list, open and continue one through the SDK's `resume` | `tests/test_transcripts.py::test_resume_after_restart`; Playwright `tests/e2e/test_sessions_e2e.py::test_continue_a_saved_session`; real: restart the desk, continue a session (2026-12-18: the agent recalled a code word after a close and `resume`) |
| R13 | ● | One-click actions come from `desk.yaml` (`label`, `prompt` with `{input}`); an action with `needs_approval` asks once on the page before its prompt is sent; git commands that change history or remotes (commit, push, merge, rebase, reset, tag, branch -d) always go through Approve / Deny, even when the project's rules allow them, through a `PreToolUse` hook that answers "ask" | `tests/test_actions.py::test_input_is_substituted`, `::test_needs_approval_asks_first`; `tests/test_permissions.py::test_git_push_asks_even_if_allowed` |
| R14 | ● | Layout per owner: navigator shown or hidden, pane widths, default role, pinned items, saved in `~/.product_desk/prefs.json`; picking a role opens every brief at that role's anchor from `roles`; no role hides the chat: it is an open / close panel in every layout and role, its state remembered, waiting approvals counted on its button while closed | `tests/test_prefs.py::test_prefs_roundtrip_layout_role_pinned`, `tests/test_layout.py::test_brief_served_with_role_anchor_only_for_briefs`; Playwright `tests/e2e/test_layout_e2e.py::test_role_opens_brief_layer`, `::test_chat_panel_opens_and_closes_and_is_remembered` |
| R15 | ● | Generic: sim-bench and a second project both work with only a `desk.yaml` each, no project names in `product_desk/`; full suite green on Windows | `tests/test_generic.py::test_no_project_names_in_package`; real: both projects open, navigate and chat (2026-12-18: a copy of sim-bench with only its desk.yaml; product-desk and trip-notebook earlier) |

**Definition of done:** every row ● with evidence in updates.md; `/code-review` → REVIEW.md with no High finding; `prd_lint.py` passes; brief.html agrees with this spec.

## 3. Plan

W1-W3 are the thin version (Stage 1). The owner uses it for a week before W4-W7 start.

```mermaid
flowchart TD
  S1["<b>● W1 Server, config, readers, project switcher</b><br/><i>product_desk/app.py, config.py, prefs.py, projects.py, readers.py, navigator.py; pyproject.toml</i>"] --> C1{{"check R1 R2 R3 R4"}}
  C1 --> S2["<b>● W2 Document pane + file watcher</b><br/><i>product_desk/documents.py, watcher.py; static/index.html</i>"] --> C2{{"check R5 R6"}}
  C2 --> S3["<b>◐ W3 Chat, approvals (page + Telegram), stop</b><br/><i>product_desk/agent_session.py, permissions.py, channels/base.py, channels/telegram.py; static/desk.js; claude-agent-sdk</i>"] --> C3{{"check R7 R8 R9 R10 R11"}}
  C3 --> G1{{"Stage 1 gate: owner uses the thin desk for a week"}}
  G1 --> S4["<b>● W4 Sessions</b><br/><i>product_desk/transcripts.py, sessions_api.py; static/sessions.js</i>"] --> C4{{"check R12"}}
  C4 --> S5["<b>● W5 Actions</b><br/><i>product_desk/actions.py</i>"] --> C5{{"check R13"}}
  C5 --> S6["<b>● W6 Layouts and roles</b><br/><i>prefs.py, layout.py, app.py; static/layout.js, layout.css</i>"] --> C6{{"check R14"}}
  C6 --> S7["<b>● W7 Second project + close-out</b><br/><i>examples/*.desk.yaml, Playwright e2e, /code-review</i>"] --> C7{{"check R15"}}
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  classDef done fill:#E3F3E5,stroke:#3E8A4B,color:#1B1714
  class S1,S2,S4,S5,S6,S7 done
  class S3 todo
  class C1,C2,C3,C4,C5,C6,C7,G1 check
```

## 3a. Architecture

One Python process on the owner's PC. Arrows are calls or messages; dashed arrows leave the PC.

```mermaid
flowchart LR
  Page["Browser page<br/><i>static/index.html, desk.js</i>"] <-->|"HTTP + WebSocket<br/>127.0.0.1 only"| App["FastAPI app<br/><i>app.py</i>"]
  App --> Reg["ProjectRegistry<br/><i>projects.py</i>"]
  Reg --> Sess["AgentSession (one per project)<br/><i>agent_session.py</i>"]
  Sess --> SDK["claude-agent-sdk<br/>ClaudeSDKClient"]
  SDK --> CLI["Claude Code CLI subprocess<br/>cwd = project folder"]
  CLI -->|"can_use_tool"| Broker["PermissionBroker<br/><i>permissions.py</i>"]
  Broker <-->|"approval card / answer"| App
  Broker <--> Chan["MessageChannel interface<br/><i>channels/base.py</i>"]
  Chan --> TG["TelegramChannel (first)<br/><i>channels/telegram.py</i>"]
  TG -.->|"outbound HTTPS, long-poll"| TGAPI["Telegram Bot API"]
  Chan -.->|"later, one file each"| Later["DiscordChannel / SlackChannel"]
  Watch["FileWatcher<br/><i>watcher.py</i>"] -->|"file changes"| App
  App --> Docs["DocumentService<br/><i>documents.py</i>"]
  Docs --> Render["render subprocess<br/>(project's render command)"]
  Reg --> Prefs[("~/.product_desk/<br/>prefs.json, sessions/")]
  Reg --> Cfg[("project/.desk/desk.yaml")]
```

## 4. Class diagram

All classes are new (this is a new repo). `ClaudeSDKClient` is the Agent SDK's client, shown for context.

```mermaid
classDiagram
  direction TB
  class DeskRoutes {
    <<API>>
    ✚ GET /api/projects
    ✚ POST /api/projects
    ✚ GET /api/nav
    ✚ GET /api/doc
    ✚ GET /api/sessions
    ✚ PUT /api/prefs
    ✚ POST /api/actions/:id
    ✚ WS /ws/:project  chat, approve, deny, stop, file changes
  }
  class DeskPage {
    <<page>>
    ✚ project switcher
    ✚ navigator pane
    ✚ document pane
    ✚ chat pane (open / close in every role)
    ✚ role picker, pane toggles, splitters
  }
  class DeskConfig {
    ✚ name: str
    ✚ navigator: List~NavSource~
    ✚ render: str
    ✚ roles: Dict
    ✚ actions: List~ActionSpec~
    ✚ load(project_root) DeskConfig
  }
  class Prefs {
    ✚ path: Path
    ✚ projects: List~Path~
    ✚ layout: Dict
    ✚ role: str
    ✚ pinned: Dict
    ✚ load() Prefs
    ✚ save()
  }
  class ProjectRegistry {
    ✚ prefs: Prefs
    ✚ add(path) Project
    ✚ select(project_id) Project
    ✚ session_for(project_id) AgentSession
  }
  class NavigatorIndex {
    ✚ config: DeskConfig
    ✚ build(project_root) NavResult
  }
  class Reader {
    ✚ name: str
    ✚ read(project_root, source) List~NavItem~
  }
  class NavSource {
    ✚ title: str
    ✚ reader: str
    ✚ file: str
  }
  class ActionSpec {
    ✚ label: str
    ✚ prompt: str
    ✚ needs_approval: bool
  }
  class NavItem {
    ✚ label: str
    ✚ path: str
    ✚ status: str
  }
  class MdTableReader {
    ✚ read(project_root, source) List~NavItem~
  }
  class CheckboxReader {
    ✚ read(project_root, source) List~NavItem~
  }
  class MdHeadingsReader {
    ✚ read(project_root, source) List~NavItem~
  }
  class SpecGlobReader {
    ✚ read(project_root, source) List~NavItem~
  }
  class DocumentService {
    ✚ render_cmd: str
    ✚ render_ok: bool
    ✚ document(path) Document
    ✚ ensure_fresh(md_path) Path
  }
  class FileWatcher {
    ✚ patterns: Set~str~
    ✚ changes() List~Change~
    ✚ watch(path)
    ✚ mark_own(path)
    ✚ bash_started()
    ✚ bash_finished()
  }
  class AgentSession {
    ✚ project_root: Path
    ✚ session_id: str
    ✚ state: str
    ✚ options(resume) ClaudeAgentOptions
    ✚ start()
    ✚ send(prompt)
    ✚ retry()
    ✚ interrupt()
    ✚ close()
  }
  class PermissionBroker {
    ✚ timeout_s: float
    ✚ ask(tool_name, input_data, context) PermissionResult
    ✚ answer(request_id, allow, text, answers) bool
    ✚ pending() List~ApprovalRequest~
    ✚ deny_all() int
    ✚ git_guard(input_data, tool_use_id, context) dict
  }
  class MessageChannel {
    <<interface>>
    ✚ send_approval(request) None
    ✚ send_text(text) None
    ✚ replies() AsyncIterator~ChannelReply~
  }
  class TelegramChannel {
    ✚ chat_id: int
    ✚ send_approval(request) None
    ✚ send_text(text) None
    ✚ replies() AsyncIterator~ChannelReply~
  }
  class TranscriptStore {
    ✚ root: Path
    ✚ add(project_id, session_id, title)
    ✚ sessions(project_id) List
  }
  class ActionRunner {
    ✚ actions: List~ActionSpec~
    ✚ run(action_id, user_input)
  }
  class ClaudeSDKClient {
    <<external API>>
    connect
    query
    receive_response
    interrupt
  }
  DeskPage --> DeskRoutes
  DeskRoutes --> ProjectRegistry
  DeskRoutes --> NavigatorIndex
  DeskRoutes --> DocumentService
  DeskRoutes --> FileWatcher
  DeskRoutes --> ActionRunner
  ProjectRegistry --> Prefs
  ProjectRegistry --> DeskConfig
  ProjectRegistry --> AgentSession
  NavigatorIndex --> Reader
  MdTableReader --|> Reader
  CheckboxReader --|> Reader
  MdHeadingsReader --|> Reader
  SpecGlobReader --|> Reader
  Reader --> NavItem
  DeskConfig --> NavSource
  DeskConfig --> ActionSpec
  AgentSession --> ClaudeSDKClient
  AgentSession --> PermissionBroker
  AgentSession --> TranscriptStore
  PermissionBroker --> MessageChannel
  TelegramChannel ..|> MessageChannel
  ActionRunner --> AgentSession
  style DeskRoutes fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style DeskPage fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style DeskConfig fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style Prefs fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ProjectRegistry fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style NavigatorIndex fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style Reader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style NavSource fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ActionSpec fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style NavItem fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style MdTableReader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style CheckboxReader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style MdHeadingsReader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SpecGlobReader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style DocumentService fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style FileWatcher fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AgentSession fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PermissionBroker fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style MessageChannel fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style TelegramChannel fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style TranscriptStore fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ActionRunner fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ClaudeSDKClient fill:#F1F1EF,stroke:#A89F92,stroke-width:1px
```

`Reader` is the shared shape of the four readers; they differ only in `read`. Approve / Deny and Stop travel over the project's WebSocket, not separate routes. `ClaudeSDKClient` methods are from the SDK's Python reference (code.claude.com/docs/en/agent-sdk/python, read 2026-11-27).

## 4a. Code sketches

Sketch, not final: these show the intended shape, not code to copy. SDK names are from the Python reference (read 2026-11-27).

**AgentSession options** (R7, R8, R9):

```python
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

def build_options(project_root: Path, broker: PermissionBroker, resume: str | None) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        cwd=str(project_root),
        setting_sources=["user", "project", "local"],   # same settings as the CLI (R7)
        permission_mode="default",              # bypassPermissions is refused before this point
        can_use_tool=broker.ask,
        include_partial_messages=True,          # StreamEvent for live text
        resume=resume,
        hooks={"PreToolUse": [HookMatcher(matcher="Bash", hooks=[broker.git_guard])]},   # R13
    )
```

**MessageChannel**: one small interface, so another channel later is one new file (R9):

```python
@dataclass(frozen=True)
class ApprovalRequest:
    request_id: str
    project: str
    kind: Literal["tool", "question", "plan"]
    tool_name: str
    target: str            # file path or command, never file contents
    summary: str           # e.g. "24 lines"
    reason: str = ""       # e.g. the git guard's reason
    questions: list = field(default_factory=list)   # AskUserQuestion
    plan: str = ""         # ExitPlanMode

@dataclass(frozen=True)
class ChannelReply:
    kind: Literal["approve", "deny", "ask", "status", "stop"]
    request_id: str | None = None
    text: str = ""

class MessageChannel(Protocol):
    async def send_approval(self, request: ApprovalRequest) -> None: ...
    async def send_text(self, text: str) -> None: ...
    def replies(self) -> AsyncIterator[ChannelReply]: ...   # only the owner's chat; others dropped

async def pump(channel: MessageChannel, broker: PermissionBroker, registry: ProjectRegistry) -> None:
    async for reply in channel.replies():
        if reply.kind in ("approve", "deny") and reply.request_id:
            broker.answer(reply.request_id, reply.kind == "approve")
        else:
            await registry.handle_remote(reply, channel)   # /ask, /status, /stop
```

**Git guard** (R13): a `PreToolUse` hook runs before every Bash call, even when the project's rules allow it, and turns history- or remote-changing git commands into an "ask". Hook names and the return shape are to be confirmed against the SDK reference in T3.1:

```python
GIT_CHANGES = re.compile(r"\bgit\s+(commit|push|merge|rebase|reset|tag|branch\s+-[dD])\b")

async def git_guard(self, input_data: dict, tool_use_id: str | None, context: HookContext) -> dict:
    command = input_data.get("tool_input", {}).get("command", "")
    if GIT_CHANGES.search(command):
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask"}}
    return {}
```

**PermissionBroker.ask**: park the request until the page or a channel answers; the first answer wins (R9):

```python
async def ask(self, tool_name: str, input_data: dict, context: ToolPermissionContext):
    request_id = uuid4().hex
    future: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
    self._waiting[request_id] = future
    await self._announce(request_id, tool_name, input_data)   # page card + every channel
    try:
        allowed = await asyncio.wait_for(future, timeout=self.timeout_s)   # 600 s
    except asyncio.TimeoutError:
        allowed = False
    finally:
        self._waiting.pop(request_id, None)
    if allowed:
        return PermissionResultAllow(updated_input=input_data)
    return PermissionResultDeny(message="Denied by the owner (or no answer in 10 min)")

def answer(self, request_id: str, allow: bool) -> None:
    future = self._waiting.get(request_id)
    if future is not None and not future.done():   # a second answer is ignored
        future.set_result(allow)
```

**Local-only guard**: other addresses, foreign `Origin` and wrong `Host` get 403 (R1, review finding A):

```python
LOCAL_HOSTS = {"127.0.0.1", "localhost"}

@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0]
    origin = request.headers.get("origin")
    if request.client.host != "127.0.0.1" or host not in LOCAL_HOSTS:
        return PlainTextResponse("local only", status_code=403)
    if origin and urlparse(origin).hostname not in LOCAL_HOSTS:
        return PlainTextResponse("foreign origin", status_code=403)
    return await call_next(request)
# The WebSocket handshake runs the same check, plus the per-launch token from the page URL.
```

## 5. New files

All <span class="tag new">NEW</span>. Paths are relative to the `product-desk` repo root.

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `pyproject.toml` | — | package `product_desk`; pins `claude-agent-sdk`, `fastapi`, `uvicorn`, `websockets`, `pyyaml`, `pydantic` | — | — | ● |
| `product_desk/__init__.py` | — | package marker (empty) | — | — | ● |
| `product_desk/__main__.py` | — | `python -m product_desk [project]`: start the server on 127.0.0.1, open the browser | `main` | — | ● |
| `product_desk/app.py` | `DeskRoutes` | FastAPI app: wires the routers below and the feature routers to one registry, starts the phone channel, puts the local-only guard in front (routes moved to `routes/` 2026-12-18) | `create_app` | `registry`, `hubs`, `launch_token` | ● |
| `product_desk/routes/guard.py` | `LocalOnly` | Local clients, local `Host` / `Origin` and the per-launch WebSocket token only | `refusal` | `token` | ● |
| `product_desk/routes/hub.py` | `ProjectHub` | Per project: file watcher, sockets, chat history replayed on reconnect, approvals to the phone | `emit`, `broadcast`, `start` | `history`, `watcher`, `sockets` | ● |
| `product_desk/routes/projects.py` | — | Routes: projects (list, add, select), `GET` / `PUT /api/prefs`, project roles | `projects_router` | — | ● |
| `product_desk/routes/documents.py` | — | Routes: navigator, document info, render OK, the raw file for the sandboxed frame | `documents_router`, `documents_factory` | `DOC_SANDBOX` | ● |
| `product_desk/routes/chat.py` | — | The project WebSocket: prompt, ask, approve / deny, stop, retry | `chat_router` | — | ● |
| `product_desk/config.py` | `DeskConfig`, `NavSource`, `ActionSpec` | Read and validate `<project>/.desk/desk.yaml`; defaults when missing; plain error naming file + key | `load` | `name`, `navigator`, `render`, `roles`, `actions` | ● |
| `product_desk/prefs.py` | `Prefs`, `PrefsUpdate` | Owner prefs in `~/.product_desk/prefs.json`: project list, layout, default role, pinned items; `PrefsUpdate` is all the page may change | `load`, `save`, `apply`, `page_prefs` | `path`, `projects`, `layout`, `role`, `pinned` | ● |
| `product_desk/projects.py` | `ProjectRegistry` | Known projects; the selected one; one `AgentSession` per project | `add`, `select`, `session_for` | `prefs`, `_sessions` | ● |
| `product_desk/readers.py` | `Reader`, `MdTableReader`, `CheckboxReader`, `MdHeadingsReader`, `SpecGlobReader` | Turn one project file (or glob) into navigator items | `read` | `name` | ● |
| `product_desk/navigator.py` | `NavigatorIndex` | Run each configured source through its reader; one result for the page | `build` | `config` | ● |
| `product_desk/documents.py` | `DocumentService` | Serve a document; render stale `.md` with the project's `render` command (no shell; OK'd once per project), else pass markdown to the page | `document`, `ensure_fresh` | `render_cmd` | ● |
| `product_desk/watcher.py` | `FileWatcher` | Poll the project's watched files; report changes; tell own edits from outside ones | `changes`, `watch`, `mark_own`, `bash_started`, `bash_finished`, `run` | `patterns`, `_mtimes` | ● |
| `product_desk/agent_session.py` | `AgentSession` | One Claude Code session over `ClaudeSDKClient`: options, streaming events, interrupt with drain, turn summary | `start`, `send`, `events`, `interrupt` | `project_root`, `session_id`, `client` | ● |
| `product_desk/permissions.py` | `PermissionBroker` | `can_use_tool` callback: park each request (tool call, question, plan) until the page or a channel answers or the timeout denies; `git_guard` hook forces "ask" on git changes | `ask`, `answer`, `pending`, `git_guard` | `timeout_s`, `_waiting` | ● |
| `product_desk/channels/__init__.py` | — | `make_channel(prefs)`: build the channel named in prefs (`telegram` today), or none | `make_channel` | — | ● |
| `product_desk/channels/base.py` | `MessageChannel`, `ApprovalRequest`, `ChannelReply` | The interface every message channel implements; `pump` routes replies to `PermissionBroker` and the project's agent | `pump` | — | ● |
| `product_desk/channels/telegram.py` | `TelegramChannel` | First channel: approval message with Approve / Deny / Show diff buttons, turn-done note, `/ask` `/status` `/stop`; long-polls the Bot API (outbound only, no open port); obeys only the configured chat id | `send_approval`, `send_text`, `replies` | `chat_id`, `_token` | ● |
| `product_desk/transcripts.py` | `TranscriptStore` | Index of sessions per project (id, title, date) in `~/.product_desk/sessions/<project>.json`; transcripts stay with the SDK | `add`, `sessions`, `get`; `past_messages` | `root` | ● |
| `product_desk/sessions_api.py` | — | Routes: `GET /api/sessions`, `POST /api/projects/{pid}/sessions/{sid}/resume`, `POST /api/projects/{pid}/sessions/new`; `indexed` makes every agent session record itself | `sessions_router`, `indexed` | — | ● |
| `product_desk/static/sessions.js` | — | Session picker above the chat: lists the project's sessions, continues the picked one, or starts a new one | — | — | ● |
| `product_desk/actions.py` | `ActionRunner` | Run a configured action: fill `{input}`, send the prompt to the project's agent | `run` | `actions` | ● |
| `product_desk/static/index.html` | `DeskPage` | Switcher + three panes | — | — | ● |
| `product_desk/static/desk.js` | — | Panes, chat over WebSocket, Approve / Deny, role switch, layout prefs | — | — | ● |
| `product_desk/static/desk.css` | — | Layout and both themes (W3 kept the base styles in `index.html`; W6's are in `layout.css`) | — | — | ✖ not needed |
| `product_desk/layout.py` | — | Roles: a brief (`brief.html`) is served with its role's anchor set before its own scripts run, unless the link names one | `is_brief`, `role_anchor`, `inject_role_anchor` | `BRIEF_NAME` | ● |
| `product_desk/static/layout.js` | `DeskLayout` | Role picker, navigator show / hide, chat open / close (badge for waiting approvals), splitters for widths, pinned documents; saved through `PUT /api/prefs` | `setProject`, `decorateNav`, `pinButton` | — | ● |
| `product_desk/static/layout.css` | — | Styles for the above; hidden panes; widths only above 700 px | — | — | ● |
| `examples/sim-bench.desk.yaml` | — | The sim-bench config from README, used by R15 | — | — | ✖ not needed: the config lives in that project's `.desk/` (git-excluded there), and this repo is public |
| `scripts/desk.bat` | — | Start the desk and open the browser on Windows | — | — | ● |

## 6. Modified files

All <span class="tag chg">CHANGED</span>. The repo is new; only the docs written with this spec exist today.

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `README.md` | — | what the desk is; status "spec drafted, not built" | + install and start commands; status per stage | R1 R15 | ● |
| `CLAUDE.md` | Lint and render | lint / render commands only | + start, test and e2e commands; entry point `product_desk/app.py` | R1 | ● |
| `ROADMAP.md` | Specs table | spec-001 Draft | spec-001 status per stage, link to REVIEW.md | R15 | ● |

## Decisions, risks, non-goals

- **Decision:** FastAPI back end plus a plain HTML/JS page in the same process, WebSocket for chat events and file changes. No Streamlit, no build step.
- **Decision:** the agent is Claude Code run through the Python `claude-agent-sdk`, so each project's CLAUDE.md, skills, hooks and permission rules apply as in the CLI.
- **Decision:** everything project-specific lives in that project's `.desk/desk.yaml`; `product_desk/` has no project names (R15).
- **Risk:** a project's `render` command is a shell command from a file in that repo. Mitigation: run it without a shell, and only after the owner OKs it once per project (R5).
- **Risk:** the git guard matches command text, so an unusual spelling (an alias, a script that runs git) slips past. Mitigation: the project's own permission rules still apply; the guard is an extra layer, not the only one.
- **Risk:** the desk and a terminal session editing the same files at once. Mitigation: R6 flags changes this session did not make.
- **Risk:** approvals waiting unseen. Mitigation: pending approvals pinned on top of the chat; Telegram alert when set up; 10 min timeout denies (R9).
- **Decision (2026-11-28):** phone use in Stage 1 is Telegram alerts (option a): the desk talks to the Telegram Bot API itself, outbound only, so it still listens on 127.0.0.1 alone. Bot token and chat id live in `~/.product_desk/prefs.json`, never in a repo or `desk.yaml`. The full desk on a phone (option c, private network + sign-in) is decided after the Stage 1 week; the mock has a phone view for that.
- **Decision (2026-11-28):** phone messaging goes through one `MessageChannel` interface (`channels/base.py`); Telegram is the first channel. Prefs pick it: `"channel": {"kind": "telegram", "token": ..., "chat_id": ...}`. A channel must work outbound only (no open port): Discord and Slack Socket Mode fit later; WhatsApp does not.
- **Risk:** Telegram's servers see tool names, file paths and short replies. Mitigation: messages carry only the tool, target and line counts; diffs and documents stay on the PC unless the owner taps Show diff.
- **Risk:** a leaked bot token. Mitigation: only the configured chat id is obeyed (R9); revoke the token with BotFather.
- **Decision (2026-11-28):** desk turns use the owner's Claude subscription login, the same as the terminal. This PC's shell sets `ANTHROPIC_API_KEY`, which takes precedence over the login, so `AgentSession` removes `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` from the agent's environment (the owner's shell is untouched). The page warns when the session's `init` message reports any `apiKeySource` other than `none` (R11). The per-turn cost (R8) is then labelled an estimate, since a subscription isn't billed per turn. Checked: with the key set, `apiKeySource` = `ANTHROPIC_API_KEY`; with it removed, `none`, and the turn succeeded.
- Decided 2026-12-18: no role hides the chat; it is an open / close panel in every layout and role (a Chat button in the header; open / closed is remembered). Picking something in Ask mode opens it. Built in W6.
- Decided 2026-12-18: sim-bench is the second project (R15); real use also on trip-notebook.
- Default action list: Draft spec, Code review, Push branch (needs approval), as in the README example; revisit after the week of use.
- Decided 2026-12-18: public GitHub repo, github.com/jonathanhexner/product-desk.
- **Non-goals:** no cloud hosting, single user on one PC; no phone layout in Stage 1 (Telegram covers approvals away from the PC); no editing documents by hand in the page; no replacement for GitHub reviews.
