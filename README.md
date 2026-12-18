# product-desk

A local web page that replaces the Claude Code terminal for product work, for any project.

```
[project switcher] | navigator              | document                  | chat
                   | roadmap, specs,        | PRD, layered brief,       | the same Claude Code agent,
                   | issues, TODO           | diagrams, reports         | run in the selected project
```

- **Home:** with no document open, a visual overview: every project as a tile with a progress bar, a status board
  (lanes from the navigator's status columns), list counts, recent sessions to resume and the action buttons.
- **Navigator:** lists what the project tracks (roadmap rows, specs and their status, open issues, open TODOs).
- **Document pane:** shows the PRD, its brief and diagrams; refreshes within seconds when a file changes.
- **Chat:** Claude Code through the Claude Agent SDK (`claude-agent-sdk`), with the project's own `CLAUDE.md`,
  skills and permission rules. Tool calls that need permission show Approve / Deny on the page.
- Runs only on `127.0.0.1`, for one user. No cloud hosting.

## One config file per project

A project opts in with `<project>/.desk/desk.yaml`. Everything project-specific lives there; the desk itself has
no project names in it. Example (sim-bench):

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

Readers: `md_table` (one table from a markdown file), `checkboxes` (open `[ ]` items), `md_headings` (headings,
optional `open` filter), `spec_glob` (`specs/*/spec.md` with its Status line). Owner prefs (projects, layout,
role, pinned items) are kept in `~/.product_desk/prefs.json`.

Layout: the header has a **Role** picker (every `brief.html` then opens at that role's anchor), a **Navigator**
button (show / hide) and a **Chat** button (open / close in every role; shows "1 waiting" when an approval is
waiting while it is closed). Drag the bars between panes to set widths (double-click for the default); **Pin**
on the document bar keeps a document on top of the navigator.

## Status

**spec-001 Implemented (2026-12-18): navigator, documents with live refresh, chat with the Claude Code agent, approvals on the page and in Telegram, Stop, saved sessions, one-click actions, layouts and roles. spec-002 (personas, feedback, code review) built; spec-003 (Ask from the page) in review. Next: a week of real use.** See [ROADMAP.md](ROADMAP.md) and
[specs/001-desk-core/spec.md](specs/001-desk-core/spec.md) (brief: `specs/001-desk-core/brief.html`).

## Run it (Windows)

```bash
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
scripts\desk.bat D:\path\to\your-project      # opens http://127.0.0.1:8765/?t=<launch token>
.venv/Scripts/python -m pytest -q                 # tests
```
