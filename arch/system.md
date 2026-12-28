# System

What talks to what. The desk runs on the owner's PC, bound to 127.0.0.1; the phone reaches it through
Tailscale; the agent is Claude Code on the owner's subscription.

```mermaid
flowchart LR
  subgraph Phone["Owner's phone (Tailscale on)"]
    PH["Desk page, phone layout<br/>Projects · Needs you · Chat"]
  end
  subgraph PC["Owner's PC"]
    TS["tailscale serve<br/>https://pc.tailnet.ts.net"]
    SRV["Desk server (FastAPI)<br/>127.0.0.1:8765 · guard"]
    PAGE["Desk page (browser on the PC)"]
    AG["Claude Code agent<br/>(Agent SDK, subscription)"]
    PL["Persona pipeline<br/>(worktrees, tests)"]
    subgraph Repo["Each project repo"]
      CODE[(code)]
      ARCH["arch/ views"]
      ST[".desk/status/*.json<br/>feature pages"]
      OP[".desk/opinions, .desk/notes<br/>written by the desk"]
      SPECS["specs, ROADMAP"]
    end
    APPS["New apps (D:\desk-apps\&lt;name&gt;)<br/>made from the phone, served at /app/"]
  end
  TG["Telegram bot"]
  PH -- "HTTPS + WebSocket, owner's devices only" --> TS --> SRV
  PAGE -- "HTTP + WebSocket" --> SRV
  SRV -- "SDK, subprocess" --> AG
  SRV -- "reads, watches" --> Repo
  AG -- "edits" --> CODE & ARCH & ST & SPECS
  PL -- "subprocess" --> AG
  SRV -- "personas at each stage change (read-only agents)" --> OP
  SRV -- "approvals" --> TG
  SRV -- "creates, serves files" --> APPS
  AG -- "builds" --> APPS
```

spec-012: each project page also offers a library (how it works, roadmap, reports) and spec pages drawn from `specs_board`; see the workspace subsystem.
