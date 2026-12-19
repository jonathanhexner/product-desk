# Where it runs

```mermaid
flowchart LR
  subgraph Tailnet["Owner's tailnet (Tailscale, WireGuard)"]
    PH["Owner's phone<br/>Chrome, home-screen app"]
    PC["Windows PC<br/>desk 127.0.0.1:8765<br/>tailscale serve :443"]
  end
  PC -- "Agent SDK, subscription login" --> AN["Anthropic"]
  PC -- "bot API, polling" --> TG["Telegram"]
  PC -- "git push" --> GH["GitHub, public repo"]
  X["Internet"] -. "port 443: no route" .-x PC
  CG["ChatGPT servers"] -- "Funnel :8443, /voice/secret/mcp only" --> VO["voice door 127.0.0.1:8767"]
  VO --- PC
```

- The PC must be on for anything to happen; the phone shows nothing when it is off.
- The voice door (spec-006) is a separate process; Funnel publishes only its port (8443), behind a secret path.
- Later: the Supabase cloud copy (spec-008).
