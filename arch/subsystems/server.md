# Server, guard and page

```mermaid
flowchart TB
  M["__main__: start, --phone"] --> APP["app.create_app"]
  APP --> G["guard.LocalOnly<br/>address · Host · Origin · token<br/>tailnet name + owner login"]
  G --> R1["routes: projects, documents, chat, sessions"]
  G --> R2["actions · personas · feedback · review"]
  G --> R3["status (feature pages)"]
  APP --> HUB["hub.ProjectHub per project<br/>watcher + WebSocket fan-out"]
  CFG["config: desk.yaml<br/>projects · prefs"] --> APP
  PAGE["static page: desk.js, home.js,<br/>layout.js, phone.js, feature.js"] -- "fetch /api/*, /ws" --> G
```
