# An approval, on the PC or the phone

```mermaid
flowchart TD
  A["Agent wants a tool: Edit, Bash, git push"] --> P{"permissions: allowed?"}
  P -- "read-only tool" --> RUN["runs"]
  P -- "desk.yaml allow_commands: a plain command<br/>(no ; | > $( ), each part trusted (spec-010)" --> RUN
  P -- "permission_mode acceptEdits: file edits" --> RUN
  P -- "needs the owner" --> C["approval card on the page<br/>(a command: Claude's plain sentence, command behind 'Show command')<br/>+ Telegram buttons<br/>+ ! on the phone's Chat tab"]
  C -- "Approve: page, phone or Telegram" --> RUN
  C -- "Deny" --> NO["agent told no"]
  RUN --> W["watcher sees the edit; page refreshes"]
```
