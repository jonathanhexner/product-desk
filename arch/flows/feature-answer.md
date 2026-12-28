# A decision answered on the phone

```mermaid
flowchart TD
  C["Claude writes .desk/status/002.json<br/>with a decision and options"] --> W["watcher: files event"]
  W --> H["Home: In flight card, 1 for you"]
  H --> FP["owner opens the feature page"]
  FP --> T["taps an option, or Other… plus a note"]
  T --> API["POST /api/status/002/answer"]
  API --> V{"decision exists?<br/>option allowed?"}
  V -- no --> E["plain error on the card"]
  V -- yes --> AJ["002.answers.json"]
  AJ --> N["Claude reads it next turn,<br/>updates the status file"]
```

spec-012: a decision may carry `answer` (the agent records an answer given in chat or by voice), `asked` and `priority`; `StatusStore.answered()` merges those with the answers file, so the page, notices and voice briefings agree.
