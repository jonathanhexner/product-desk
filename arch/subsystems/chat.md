# Chat, approvals and the phone channel

```mermaid
flowchart LR
  PG["Chat panel / Chat tab"] -- "WebSocket /ws/{project}" --> CH["routes/chat"]
  CH --> S["agent_session.AgentSession<br/>Claude Agent SDK"]
  S -- "can_use_tool" --> P["permissions<br/>git always asks"]
  P -- "approval card" --> PG
  P -- "Approve / Deny buttons" --> TG["channels/telegram"]
  S --> T["transcripts: saved sessions, resume"]
  A["actions: desk.yaml buttons"] --> S
  X["agent_context: desk conventions<br/>status files, answers, views commands"] -- "appended to the<br/>Claude Code system prompt" --> S
```

**Feature chat (spec-009).** A `prompt` message may carry `about: <feature id>`; the server puts `feature_context()` in front of the text (PRD, views, opinions and notes to read), so the same project session answers as that feature's agent.

spec-010: a project's desk.yaml can set `permission_mode` (wins over the owner's prefs, never bypass) and
`allow_commands` (`permissions.trusted_command`: quote-aware, every `&&` part must start with a trusted prefix or
`cd` into the project; `;`, pipes, redirects, `$(`, backticks and backslashes outside quotes always ask).
New apps trust the desk's `check_app` command and plain git (add, commit, status, log, diff, show); push still asks.

spec-011: Claude's replies render as formatted text in the page (`desk.js` `mdRender` / `mdInline`): headings,
lists, code, quotes, tables, http(s) links. Built from DOM nodes with `textContent`, never `innerHTML`, so HTML in a
reply shows as text. The streaming bubble keeps the raw text and re-renders it whole on each chunk.

spec-012: the conventions tell the agent to record `answer` when the owner answers anywhere, set `asked` and `priority`, ask once, close finished specs, and save a report per piece of work in `.desk/reports/`. A turn on the subscription is labelled "no charge" with the API-price estimate.
