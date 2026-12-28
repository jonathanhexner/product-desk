# Owner's workspace (spec-009)

Confidence: high, drawn from `workspace.py`, `static/workspace.js` and the tests.

What the owner sees first and how they move around. Every screen has an address, a Back button and a
breadcrumb trail; the browser's back works. "Needs you" sits on top of the navigator (the Needs you tab on a phone).

```mermaid
flowchart LR
  P["#/ Projects<br/>what's left · needs you · + New app"] --> T["#/p/id Timeline<br/>needs you · in flight · coming up · done by day"]
  T --> F["#/p/id/f/fid/tab Feature<br/>Brief · Status · PRD · Views · Screens · Opinions · Notes"]
  T --> E["#/p/id/all Everything<br/>(spec-004 lists and boards, Stalled lane)"]
  T --> S["#/p/id/s/folder Spec (spec-012)<br/>numbers · requirements bar · diagrams<br/>(timeline: in flight · planned · stalled)"]
  T --> L["#/p/id/lib/shelf Library (spec-012)<br/>How it works · Roadmap · Reports"]
  F --> D["#/p/id/doc/path Document"]
  N["Needs you (side bar / tab)"] --> F
  F -- "Chat about this feature" --> C["Chat: messages carry about=fid"]
  F -- "Quick note" --> NT[".desk/notes/fid.json + inbox line"]
  P -- "+ New app: name + idea (spec-010)" --> NA["POST /api/projects/new, then the idea<br/>goes to the chat as the first message"]
  T -- "Open app ↗" --> AP["/app/id/ in a new tab"]
  T -- "💬 Chat" --> C
```

## Where each part comes from

```mermaid
flowchart TB
  SJ[".desk/status/fid.json (Claude)"] --> NO["notices(): open decisions,<br/>you-steps due now, chat approvals"]
  AJ[".desk/status/fid.answers.json"] --> NO
  SJ --> TL["timeline(): in flight, upcoming,<br/>history + shots by day"]
  GIT["git log, 14 days"] --> TL
  SJ --> FP["feature_papers(): prd + views<br/>(status first, else prds/n*/prd.md,<br/>views.yaml features, system + subsystems)"]
  VY["arch/views.yaml"] --> FP
  PRD["PRD sections: purpose, background, user impact, risks"] --> BR["feature_brief(): the ask, problem,<br/>background, context, key chart, impact, risks"]
  SJ --> BR
  SP["specs/*/spec.md, prds/*/prd.md"] --> SB["specs_board: status, requirements,<br/>diagrams; git date per folder;<br/>open + 30 days unchanged = stalled"]
  GIT --> SB
  SB --> TL
  VY --> LB["library: views grouped, roadmap,<br/>reports/ + .desk/reports/ (dated)"]
  SJ --> OR["OpinionRunner: every 120 s, one feature<br/>whose opinions are older than its step"]
  OR -- "each persona, read-only, $2 cap" --> OJ[".desk/opinions/fid.json"]
  FP & OJ & NT[".desk/notes/fid.json"] --> CTX["feature_context(): first lines<br/>of a feature chat message"]
```

## Routes

| Route | Returns |
|---|---|
| `GET /api/notices` | what waits for the owner, every project |
| `GET /api/timeline?project=` | in flight, coming up, done by day |
| `GET /api/feature/{fid}?project=` | the PRD and views with fallbacks |
| `GET /api/opinions/{fid}`, `POST .../refresh` | persona opinions; ask again now |
| `GET/POST /api/notes/{fid}` | the owner's quick notes |
| WebSocket `prompt` with `about` | a chat message about one feature |

spec-012: `notices()` skips decisions the agent marked `answer` (answered in chat), dates each ask (`asked`, else the
feature's `updated`) and sorts chat approvals, then `priority` 1-3, then oldest. The timeline adds the project's open
specs from `specs_board` and the folder's newest commit (`last_change`); the page warns when it is over 30 days old.
