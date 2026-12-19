# An approval, on the PC or the phone

```mermaid
flowchart TD
  A["Agent wants a tool: Edit, Bash, git push"] --> P{"permissions: allowed?"}
  P -- "read-only tool" --> RUN["runs"]
  P -- "needs the owner" --> C["approval card on the page<br/>+ Telegram buttons<br/>+ ! on the phone's Chat tab"]
  C -- "Approve: page, phone or Telegram" --> RUN
  C -- "Deny" --> NO["agent told no"]
  RUN --> W["watcher sees the edit; page refreshes"]
```
