# Feature, decision and view states

## A feature (desk.yaml `lifecycle`, default)

```mermaid
stateDiagram-v2
  direction LR
  [*] --> PRDWritten
  PRDWritten --> PRDReviewed
  PRDReviewed --> PlanApproved
  PlanApproved --> Built
  Built --> CodeReviewed
  CodeReviewed --> TriedForReal
  TriedForReal --> CIGreen
  CIGreen --> Merged
  Merged --> Shipped
  CodeReviewed --> Built: findings
  TriedForReal --> Built: problem
```

## A decision

```mermaid
stateDiagram-v2
  [*] --> Waiting: Claude asks
  Waiting --> Decided: owner taps
  Waiting --> Assumed: loop picks the recommended option
  Assumed --> Overruled: owner changes it
  Overruled --> [*]: becomes new work
  Decided --> [*]
```

## A view

```mermaid
stateDiagram-v2
  [*] --> Unchecked
  Unchecked --> Current: views stamp
  Current --> Stale: a file of its modules changed
  Stale --> Current: view updated, then stamp
```
