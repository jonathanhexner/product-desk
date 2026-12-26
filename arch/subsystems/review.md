# Personas and review

```mermaid
flowchart LR
  B["Ask a persona, button on a section"] --> PA["personas_api"] --> PS["personas: read-only agent, $1 cap"]
  F["Like / Dislike / Question"] --> FB["feedback.md"]
  CR["Code review button"] --> RV["review: runs /code-review,<br/>findings table, High blocks Implemented"]
```

**Opinions (spec-009).** The default personas are CEO, end user, product designer, architect, tester (QA), UI expert and data engineer (eng lead and app designer stay available in desk.yaml). `OpinionRunner` asks them about each feature by themselves when its stage changes and saves each answer to `.desk/opinions/<id>.json`; the feature page shows them under Opinions.
