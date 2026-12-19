# Personas and review

```mermaid
flowchart LR
  B["Ask a persona, button on a section"] --> PA["personas_api"] --> PS["personas: read-only agent, $1 cap"]
  F["Like / Dislike / Question"] --> FB["feedback.md"]
  CR["Code review button"] --> RV["review: runs /code-review,<br/>findings table, High blocks Implemented"]
```
