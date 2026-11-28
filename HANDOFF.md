# Hand-off: product-desk (from sim-bench session, 2026-11-27)

Read this first in any new session in this repo. It is the full context; nothing else is needed.

## What this is
A local web app that replaces the Claude Code terminal for product development, for **any** project:
navigator (roadmap / specs / issues / TODO) · document pane (PRDs, layered briefs, diagrams, reports) · chat with
the same Claude Code agent through the Claude Agent SDK (Python `claude-agent-sdk`), running in the chosen
project's folder with that project's `CLAUDE.md`, skills and permission rules.

Origin: sim-bench spec-121 (`D:\sim-bench-117\specs\121-product-desk\` — spec.md, tasks.md, updates.md, brief.html).
Owner decision 2026-11-27: make it generic and a **separate repo** (this one). sim-bench later adopts it with one
`.desk/desk.yaml`; sim-bench's spec-121 will shrink to those adoption steps (done in the sim-bench session, not here).

## Owner decisions so far
- Separate repo, name `product-desk`. Local only for now: **no GitHub remote yet**; ask the owner before creating
  one and whether public or private.
- Generic from day one; thin first version recommended (navigator + document pane + chat with approvals), layouts
  and one-click actions after a week of real use. Owner has not yet picked thin vs full.
- Still open: sign-in/billing for SDK turns (subscription vs API key); whether the CEO role hides the chat; which
  second project to test the config against; default action list.

## Design (generic)
```
product-desk core: server · page · agent session · approvals · transcripts · watcher · readers
   reads  <project>/.desk/desk.yaml  → navigator sources, render command, roles, actions
page: [project switcher] | navigator | document | chat (agent cwd = selected project)
```
Example config (sim-bench):
```yaml
name: Albumify
navigator:
  - {title: Roadmap,   reader: md_table,    file: ROADMAP.md, table: Specs}
  - {title: Sightings, reader: md_headings, file: docs/project/SIGHTINGS.md, filter: open}
  - {title: TODO,      reader: checkboxes,  file: TODO.md}
render: ".venv/Scripts/python scripts/md2html.py {file}"   # optional; default = in-browser markdown
roles: {ceo: top, eng: eng, arch: arch, app: app, prod: prod}   # role -> #anchor in brief.html
actions:
  - {label: Draft spec,  prompt: "/prd {input}"}
  - {label: Code review, prompt: "/code-review"}
  - {label: Push branch, prompt: "push the current branch", needs_approval: true}
```
Carry over from spec-121 R1-R15 (re-word as generic): 127.0.0.1 only (others 403); docs refresh within 3 s of a
file change; Approve/Deny on the page via `can_use_tool`, no answer in 10 min = deny, refuse `bypassPermissions`;
Stop = `interrupt()` then drain old output before the next query; resume sessions; cost (`ResultMessage.total_cost_usd`)
and context per turn; plain failure messages; prefs in `~/.product_desk/prefs.json`; git actions still need approval.
New for generic: config schema + validation with clear errors; project switcher (one agent session per project);
three readers (md_table, checkboxes, md_headings) + a spec-glob reader (`specs/*/spec.md` + Status line).

Stack: FastAPI + plain HTML/JS page (no Streamlit), WebSocket for streaming events and file changes.

## Agent SDK facts (verified 2026-11-27 at code.claude.com/docs/en/agent-sdk/python)
`ClaudeSDKClient`: connect, query, receive_response, receive_messages, interrupt, disconnect.
`ClaudeAgentOptions`: cwd, setting_sources ("user"/"project"/"local"; "project" loads CLAUDE.md), skills,
permission_mode (default, acceptEdits, plan, dontAsk, bypassPermissions, auto), allowed_tools, disallowed_tools,
can_use_tool, resume, continue_conversation, fork_session, include_partial_messages.
`can_use_tool(tool_name, input_data, ToolPermissionContext)` → `PermissionResultAllow(updated_input=...)` or
`PermissionResultDeny(message=..., interrupt=...)`. `StreamEvent` for partial output. Claude Code 2.1.295 on this PC;
`claude-agent-sdk` not installed anywhere yet.

## How specs are written here (same rules as sim-bench)
- `specs/NNN-<name>/` with spec.md, tasks.md, updates.md, brief.html. No code before the owner approves the spec.
- spec.md six sections in order: objective ≤3 lines; requirements ≤15 rows `# | Status | Requirement | How we know
  it works` (each check names a test or real result) + Definition of done; mermaid plan flowchart ending each step
  on a check node naming requirement ids; mermaid class diagram (`direction TB`, green new
  `fill:#E3F3E5,stroke:#3E8A4B`, amber changed `fill:#FFF1D6,stroke:#C98A1B`, ✚/✎/✖ before members,
  `<<page>>`/`<<API>>` stereotypes); new-files table `File | Class | Responsibility | Methods | Attributes | Status`;
  modified-files table. Status ● ◐ ○. Then decisions, risks, non-goals.
- Lint and render with sim-bench's tools (no copy here yet):
  `D:/sim-bench/.venv/Scripts/python D:/sim-bench-117/scripts/prd_lint.py specs/NNN-x/spec.md --render`
  `D:/sim-bench/.venv/Scripts/python D:/sim-bench-117/scripts/md2html.py specs/NNN-x/*.md`
- brief.html = layered interactive page: CEO layer always visible (status chips, what/why, dated timeline,
  recommendation + 2-3 option cards, 3-4 key numbers); role tabs L2 eng / L3 arch / L4 app designer / L4 product
  designer with deep links `#eng #arch #app #prod #all`; nested `<details>`; inline SVG (not mermaid) inside tabs;
  no photos/base64. Reuse CSS/JS from `D:\sim-bench-117\specs\121-product-desk\brief.html` (localStorage key
  `brief-desk001-tab`).
- Responses to the owner ≤150 lines, plain words, diagrams over prose, define jargon inline.
