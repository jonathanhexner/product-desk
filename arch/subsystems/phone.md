# Phone and feature pages

```mermaid
flowchart TB
  subgraph Phone
    TABS["phone.js: Projects · Needs you · Chat tabs"]
    FP["feature.js: feature page<br/>stages · now · next you / Claude · decisions · lifecycle · details"]
  end
  TS["tailscale serve"] --> G["guard: tailnet name + owner login"]
  TABS --> FP
  FP -- "GET /api/status, /api/status/{id}" --> STR["status.StatusStore"]
  FP -- "POST /api/status/{id}/answer" --> STR
  STR -- "reads" --> SJ[".desk/status/{id}.json<br/>written by Claude"]
  STR -- "writes" --> AJ[".desk/status/{id}.answers.json<br/>written by the desk"]
  AJ -- "read on its next turn" --> AG["Claude"]
  AG -- "updates" --> SJ
  CG["ChatGPT voice"] -- "HTTPS, Funnel :8443<br/>/voice/secret/mcp" --> VO["voice.py: MCP tools<br/>status · what's new · decisions ·<br/>answer · add request"]
  VO -- "reads" --> SJ
  VO -- "answers" --> AJ
  VO -- "appends" --> IN[".desk/inbox.md"]
  IN -- "picked up" --> AG
```

**Home-screen icon.** `static/manifest.json` and the icons make "Add to home screen" give a real app icon. The manifest has no `start_url`, so the icon opens the link it was added from, token included; a link without `?t=` would load the page but not the chat.

spec-012: voice briefings count a decision answered in chat (`answer`) as answered.
