# Persona pipeline: understand a project, check a change, or build it

The pipeline sends one request through a set of **stages**. Each stage is a persona or a step, described by a
**skill** (`.claude/skills/desk-*/SKILL.md`), and runs as one Claude Code call. Stages that don't depend on each
other run in parallel. The result is one **run page** (`index.html`) with diagrams and short critiques
(5-10 bullets of at most 20 words per persona) and a product lead's summary on top.

Most requests are about *understanding*: "how does X work?", "what do the personas think of this idea?".
The full ceremony (plan, build, verify) is only for big changes.

## Quick start

```bash
# plan and run in one go (the planner picks the template)
.venv/Scripts/python -m product_desk.pipeline go "How does an album get built from a trip's photos?" --project D:/my-project

# or choose the template yourself
.venv/Scripts/python -m product_desk.pipeline go "Add a dark mode" --project D:/my-project --template change

# build a big change (full template): the test command is required and must exist
.venv/Scripts/python -m product_desk.pipeline go "Add an album export command" --project D:/my-project \
    --template full --test-command "D:/my-project/.venv/Scripts/python -m pytest"

# plan only: writes run.yaml so you (or Claude) can read or edit it; check it; then run it
.venv/Scripts/python -m product_desk.pipeline plan "Add a dark mode" --project D:/my-project
.venv/Scripts/python -m product_desk.pipeline check D:/my-project/.desk/runs/<run>
.venv/Scripts/python -m product_desk.pipeline run D:/my-project/.desk/runs/<run>

# where is it? / recent runs / remove a run's build worktree
.venv/Scripts/python -m product_desk.pipeline status D:/my-project/.desk/runs/<run>
.venv/Scripts/python -m product_desk.pipeline list --project D:/my-project
.venv/Scripts/python -m product_desk.pipeline clean D:/my-project/.desk/runs/<run>
```

## Two kinds of command

| For Claude (or you) | For you only |
|---|---|
| `plan`, `go`, `run`, `check`, `status`, `list`, `clean` | `approve <run> <gate> [--answer "..."]`, `answer <run> "..."`, `override <run> <stage>`, `approve-plan <run>` |
| Safe to allow in Claude Code's permissions | Ask you to type `yes` at a terminal; they refuse when run from a pipe or an agent's shell |

Your decisions are stored outside the project, in `~/.product_desk/runs/<id>.json`, written only by your commands.

Open `<run>/index.html` in a browser, or in the desk: runs are listed under **Pipeline runs** in the navigator
(projects without a `desk.yaml` get this by default; see below).
Runs use your Claude Code subscription login, never an API key. Diagrams need an internet connection (mermaid loads from a CDN).

**Which Claude Code:** stages run your **installed** CLI (the `claude` on PATH; npm's `claude.cmd` is resolved to the
`claude.exe` it starts). Choose another with `--cli bundled` (the SDK's own copy) or `--cli <path to claude.exe>`, or set
`"cli"` in `~/.product_desk/prefs.json`, which also applies to the desk's chat. If no installed CLI is found, the bundled
copy is used; the first line of output always says which one runs.

## When a run stops or waits: what to type

| The run says | What it means | What you type |
|---|---|---|
| `status: needs-approval` | run.yaml's safety settings changed since you approved them (or it is a new run that can change code); the page lists what changed | If you agree: `approve-plan <run>`, then `run <run>` |
| `status: waiting`, waiting on `intake` / `integrate` | A **gate** (full template): it wants your OK and maybe answers | `approve <run> intake --answer "Use zip files."`, then `run <run>` |
| `status: stopped`, stopped by `intake` (park) | The request is too vague; intake asked questions | `answer <run> "Families = my own trips; better = fewer strangers in photos"`, then `run <run>` (intake runs again with your answers) |
| `status: stopped`, stopped by `program-manager` (park / drop) | It judged the change not worth doing now; the Overview says why and what to do instead | Accept it, or go ahead anyway: `override <run> program-manager`, then `run <run>` |
| `status: failed` | A stage errored, the tests failed, or a stage said `fail` | Read the red stage's tab; fix the cause; `run <run>` again (only failed and skipped stages re-run) |
| `status: done` | Everything ran and nothing objected | Read the Overview |

The command line prints one line per stage as it changes, and the final status with the exact next command.

## The three templates

```mermaid
flowchart LR
  subgraph U["understand (default for questions)"]
    direction LR
    m1["Project map"] --> p1["Architect"] & p2["Head of eng"] & p3["Product designer"] & p4["CEO"] --> i1["Product lead"]
  end
```

```mermaid
flowchart LR
  subgraph C["change (check an idea, no code)"]
    direction LR
    m2["Project map"] & in2["Intake"] --> pm2["Program manager"] & a2["Architect"] & e2["Head of eng"] & d2["App designer"] --> i2["Product lead"]
  end
```

```mermaid
flowchart LR
  subgraph F["full (big change, builds in a git worktree)"]
    direction LR
    m3["Project map"] & in3["Intake ⏸"] --> pm3["Program manager"] & a3["Architect"] & x3["Designers, eng"] --> i3["Product lead ⏸"] --> pt["Plan + tests"] --> b["Build"] --> v["Verify"]
  end
```

⏸ = a **gate**: the run pauses until you approve (and answer the questions it asks).
Cheap checks run first: Intake, then the Program manager; the other personas run only if neither says `park` / `drop`.
A stop skips the later stages, but the Product lead still runs and explains the stop and the alternatives.

## How to read a run page

| Tab | What it tells you |
|---|---|
| Overview | The product lead's summary and recommendation first, any gate or stop with the command to type, then the stage graph (green fine, amber concerns / park / running, grey waiting or skipped, red failed / drop / fail) |
| Project map | System diagram and a lower-level diagram of the part the request is about; where to start reading |
| One tab per persona | Verdict chip, one-line summary, 5-10 bullets, questions for you |
| All diagrams | Every diagram from every stage, in one place |

## The run file (`<run>/run.yaml`)

`plan` writes a first `run.yaml` from a template. **Claude (or you) may then edit it freely**: add or remove personas,
add custom stages with their own skills, change `needs`, models, budgets. `check` validates it without running, and
`run` validates it again. Edits that change a **safety setting** need your `approve-plan` before the run starts:
gates, stop rights, build stages, the test command, the skills of stages that touch code, the project folder, a
stage budget above $5, or a run budget above $15. Adding an ordinary read-only persona needs no approval.

| Field | Meaning |
|---|---|
| `request`, `project`, `template`, `reason` | What was asked, where, and why this template |
| `concurrency` | How many stages may run at once (1-8, default 3) |
| `test_command` | The command the desk runs for `run_tests` stages: one plain command, no `&`, `|`, `;` or redirection; a relative program path is taken from the project |
| `max_run_usd` | Stop starting new stages once the run has spent this much (default $15, estimate) |
| `stages[].id` / `skill` / `title` | Stage name, the skill file it follows, the tab title |
| `stages[].needs` | Stages whose output it reads; this is what makes the DAG |
| `stages[].gate` | Pause after this stage until the owner approves |
| `stages[].stops_run` | A `block` / `park` / `drop` verdict here skips everything after it |
| `stages[].after` | Stages that must finish first, without reading their output (cheap stops first) |
| `stages[].always` | Runs even when earlier stages were skipped (the product lead, to explain a stop) |
| `stages[].kind` | `analysis` (read-only) or `build` (edits files, only inside the run's worktree) |
| `stages[].in_worktree` | Reads the worktree instead of the project (verify) |
| `stages[].run_tests` | The desk runs `test_command`: after a build (with `fix_loops` rounds of fixes), before a check |
| `stages[].model`, `max_usd`, `timeout_s` | Per-stage model, budget cap and time limit |

Checks: no cycles, no unknown `needs`, every skill exists, a template's required stages stay, only `full` may build,
and `run_tests` needs a `test_command`.

## The shared project map

Each run's map is saved to `<project>/.desk/context/map.json`. The next run's map stage starts from it and checks
and corrects it against the code, so maps stay consistent between runs.

## Files a run writes

```
<project>/.desk/runs/<date-time>-<request>/
  run.yaml          the plan (stages and what each needs)
  state.json        status, verdict, test result and cost per stage (written only by the runner)
  stages/<id>.json  each stage's output, written once by the runner (stages can't write each other's notes)
  index.html        the run page
```

## What a stage can touch

- **No stage has a shell.** The desk runs the test command itself: an argument list, no shell, a time limit.
- **Reads:** only inside the project (and the run's worktree). Search patterns must be relative.
- **Writes:** only build stages, only inside the run's git worktree (`~/.product_desk/wt/<id>`), never in
  `.claude/`, `.git/`, `.desk/`, `.mcp.json` or a top-level `conftest.py`.
- **Settings:** stages load no settings files; the project's `CLAUDE.md` is passed to them as text.
- **Inputs:** a stage reads only the outputs of the stages it `needs`, quoted as data. One `run` per run folder at a time.

**Limits to know.**
- The tests a build stage writes are code, and the desk runs them with your user rights. That is why a run that
  builds needs your `approve-plan` and its gates.
- The owner commands stop an agent's shell, not a program that can run arbitrary code as you. Keep Claude Code's
  permissions so that it asks you before running arbitrary commands or writing outside the project.

## Add or change a persona

1. Copy a skill folder, e.g. `.claude/skills/desk-architect/` to `.claude/skills/desk-security/`, and edit `SKILL.md`
   (keep the "Check" list and the verdicts). A project can override any skill in its own `.desk/skills/<name>/SKILL.md`.
2. Add it to `PERSONAS` in `product_desk/pipeline/config.py` so the planner can choose it.

## See runs in the desk

Projects without a `desk.yaml` list runs by default. With your own `desk.yaml`, add:

```yaml
navigator:
  - {title: Pipeline runs, reader: runs, glob: ".desk/runs/*/run.yaml"}
```

## Code map

| File | Role |
|---|---|
| `product_desk/pipeline/config.py` | Run file model, DAG checks, safety fields, templates |
| `product_desk/pipeline/plan.py` | Planner: AI picks the template; the desk writes the first `run.yaml` |
| `product_desk/pipeline/runner.py` | Runs the DAG: safety check, lock, parallel stages, gates, stops, tests, cache, `check` |
| `product_desk/pipeline/owner.py` | Your decisions, stored outside the project |
| `product_desk/pipeline/testcmd.py` | The test command, run without a shell |
| `product_desk/pipeline/agent.py` | One Claude Code call per stage (Agent SDK); the guard on every tool call |
| `product_desk/pipeline/output.py` | The output contract: verdict, bullets (5-10, ≤20 words), questions, diagrams |
| `product_desk/pipeline/page.py` | The run page |
| `product_desk/pipeline/skills.py` | Loads `SKILL.md` files |
| `tests/test_pipeline.py` | Tests with a fake agent |
