# Persona pipeline

```mermaid
flowchart LR
  REQ["request"] --> PLAN["plan: template understand / change / full"]
  PLAN --> ST["stages in parallel, cheap stops first"]
  ST --> WT["build in a git worktree"]
  WT --> TC["test command, no shell"]
  ST --> OW{{"owner gate<br/>terminal: approve / answer"}}
  ST --> PAGE["run page .desk/runs/{id}/index.html"]
```
