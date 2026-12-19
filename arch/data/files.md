# Files the desk reads and writes

| File | Where | Written by | Read by |
|---|---|---|---|
| `.desk/desk.yaml` | each project | owner / Claude | desk: navigator, actions, personas, `status_dir`, `lifecycle` |
| `.desk/status/<id>.json` | each project | Claude | desk: feature pages |
| `.desk/status/<id>.answers.json` | each project | desk (owner's taps) | Claude, desk |
| `.desk/inbox.md` | each project | voice door (owner's requests) | Claude: picks up and ticks |
| `arch/views.yaml` and the views | each project | Claude; generated views by `views generate` | desk: Views list, stale check, CI |
| `~/.product_desk/prefs.json` | owner's home | desk | desk: projects, layout, role, `phone` |
| `~/.product_desk/secrets.json` | owner's home, outside every repo | desk, voice door | `desk_token` (phone link), `voice_secret` (voice door path) |
| `~/.product_desk/sessions/` | owner's home | desk | desk: saved chats |
| `feedback.md`, `REVIEW.md` | spec folders | desk | owner, Claude |

```mermaid
erDiagram
  PROJECT ||--o{ FEATURE_STATUS : "status_dir"
  FEATURE_STATUS ||--o{ DECISION : has
  DECISION ||--o| ANSWER : "answers file"
  PROJECT ||--o| VIEWS_INDEX : "arch/views.yaml"
  VIEWS_INDEX ||--o{ MODULE : lists
  VIEWS_INDEX ||--o{ VIEW : lists
  VIEW }o--o{ MODULE : covers
```
