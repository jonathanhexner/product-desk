# Files the desk reads and writes

| File | Where | Written by | Read by |
|---|---|---|---|
| `.desk/desk.yaml` | each project | owner / Claude; the desk writes it for a new app | desk: navigator, actions, personas, `status_dir`, `lifecycle`, `app` (Open app), `permission_mode` |
| `<apps root>/<name>/` | `D:\desk-apps` (or `PRODUCT_DESK_APPS`) | desk (new app: git repo, CLAUDE.md, desk.yaml), then Claude | desk: `/app/<id>/` serves it, dot files never |
| `.desk/status/<id>.json` | each project | Claude | desk: feature pages |
| `.desk/status/<id>.answers.json` | each project | desk (owner's taps) | Claude, desk |
| `.desk/inbox.md` | each project | voice door, notes (owner's requests) | Claude: picks up and ticks |
| `.desk/opinions/<id>.json` | each project | desk (personas, at every stage change) | owner (Opinions tab), Claude |
| `.desk/notes/<id>.json` | each project | desk (owner's quick notes on a feature) | owner (Notes tab), Claude |
| `arch/views.yaml` and the views | each project | Claude; generated views by `views generate` | desk: Views list, stale check, CI |
| `~/.product_desk/prefs.json` | owner's home (or `PRODUCT_DESK_HOME`) | desk | desk: projects, layout, role, `phone` |
| `~/.product_desk/secrets.json` | owner's home, outside every repo | desk, voice door | `desk_token` (phone link), `voice_secret` (voice door path) |
| `~/.product_desk/sessions/` | owner's home | desk | desk: saved chats |
| `feedback.md`, `REVIEW.md` | spec folders | desk | owner, Claude |

```mermaid
erDiagram
  PROJECT ||--o{ FEATURE_STATUS : "status_dir"
  FEATURE_STATUS ||--o{ DECISION : has
  DECISION ||--o| ANSWER : "answers file"
  FEATURE_STATUS ||--o{ FEATURE_VIEW : "views (file or href, highlight)"
  FEATURE_STATUS ||--o{ SHOT : shots
  FEATURE_STATUS ||--o{ EVENT : history
  FEATURE_STATUS ||--o{ OPINION : "opinions file, one per persona"
  FEATURE_STATUS ||--o{ NOTE : "notes file"
  PROJECT ||--o| VIEWS_INDEX : "arch/views.yaml"
  VIEWS_INDEX ||--o{ MODULE : lists
  VIEWS_INDEX ||--o{ VIEW : lists
  VIEW }o--o{ MODULE : covers
```

spec-012: status files add `answer`, `asked`, `priority` on decisions and `asked`, `priority` on next steps. The desk reads `specs/*/spec.md` and `prds/*/prd.md` plus `git log` for dates (never writes them), and lists `reports/`, `.desk/reports/` (written by the agent) in the library.
