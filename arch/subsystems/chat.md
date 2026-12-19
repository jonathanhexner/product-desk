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
