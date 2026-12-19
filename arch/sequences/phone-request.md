# A phone request through Tailscale

```mermaid
sequenceDiagram
  participant P as Phone (Chrome)
  participant T as tailscale serve (PC)
  participant G as Desk guard
  participant A as Desk API
  P->>T: HTTPS GET /api/status (WireGuard, tailnet)
  T->>G: HTTP to 127.0.0.1:8765, Host pc.tailnet.ts.net, Tailscale-User-Login owner
  G->>G: client 127.0.0.1 or 100.64/10? Host in phone.hosts? login in phone.logins?
  alt all true
    G->>A: pass
    A-->>P: 200 JSON
  else Funnel or another user
    G-->>P: 403 not your device
  end
  P->>T: WSS /ws/{project}?t=token
  T->>G: WebSocket upgrade
  G->>G: same checks plus the token
```
