"""What the desk tells the agent about the project's feature pages and views (spec-005).

Appended to Claude Code's own system prompt in every desk chat, so the agent keeps the feature status
files and the architecture views current without being asked each time. Built from the project's desk.yaml.
"""

from __future__ import annotations

import sys
from pathlib import Path

from product_desk.config import DeskConfig
from product_desk.views import INDEX

__all__ = ["desk_context"]


def desk_context(project_root: Path, config: DeskConfig) -> str:
    steps = "; ".join(f"{i}: {s}" for i, s in enumerate(config.lifecycle))
    views_cmd = f'"{sys.executable}" -m product_desk.views'
    has_views = (project_root / INDEX).is_file()
    lines = [
        "## product-desk conventions for this project",
        "The owner follows this project on product-desk, often from the phone. Keep these files current.",
        "",
        f"Feature pages: for each feature (PRD) you work on, keep `{config.status_dir}/<id>.json` (create the folder if needed).",
        "JSON keys: title, headline (one sentence, plain words), updated (ISO time), step (index into the lifecycle below),",
        "stages [{label, state: done|now|todo|warn|parked, note}], now (what is happening right now),",
        "next [{who: you|claude|other, what, when, ask}] (\"you\" = the owner; a \"you\" step with when \"now\" or empty",
        "shows under Needs you, so set ask: decision|look|try|merge|stuck|prd and say what you need and why),",
        "decisions [{id, question, why,",
        "options [{id, label, detail, recommended, implications [what follows if picked]}], allow_other}]",
        "(2-3 options, the recommended one marked),",
        "brief {ask (one line: what the owner decides or approves), problem (1-2 sentences), background [<=3 bullets],",
        "context [{label, file|href}] (the architecture docs to click into), numbers [{label, value, note}],",
        "impact {product, engineering, business}, risks [], key_view (the one chart that explains it, a views file)}:",
        "the top of the feature page, written like a short management presentation; few words, the critical facts,",
        "details [{title, summary, state, items [{text, state}]}], links [{label, href}],",
        "prd (the PRD file), views [{kind: mock|system|subsystem|flow|sequence|classes|tests|state|data|contract, title,",
        "file, new, highlight}] (every feature has its own mock, flow, classes and tests views, new: true; a project",
        "view it changes is listed with new: false and highlight: [the box labels it changes]),",
        "shots [{file, caption, at}] (phone-width screenshots after a build), history [{at, what}] (what happened, for",
        "the owner's timeline). Persona opinions (.desk/opinions/<id>.json) and the owner's notes (.desk/notes/<id>.json)",
        "are written by the desk: read them, never write them; act on notes like inbox lines.",
        f"Lifecycle steps: {steps}.",
        f"The owner's answers are in `{config.status_dir}/<id>.answers.json` ({{decision id: {{choice, note, at}}}}):",
        "read it before continuing a feature, act on the answers, then drop answered decisions from the status file.",
        "Never write the answers file. Update the status file whenever the feature's state, next steps or questions change.",
        "When the owner answers a decision anywhere else (chat, voice, a brief), set its `answer` (the choice, in plain",
        "words) right away, so it stops showing under Needs you; then drop it as above. Give every decision and \"you\"",
        "step `asked` (ISO date it was first asked) and `priority` (1 = do first, blocks work; 2 = normal; 3 = whenever).",
        "Put one ask in one place: when two features wait on the same thing (one phone test), list it in one feature and",
        "make the other a claude step \"after <that>\". Close a spec's status line when its work ends (Implemented,",
        "Parked): the desk shows an open spec with no commit in 30 days as stalled.",
        "After each piece of work (a build, a test run, a review, an experiment), save a short report the owner can",
        "read later in `.desk/reports/<YYYY-MM-DD>-<slug>.html` (or `.md`): what was done, the result, the evidence.",
        "The desk lists them under Reports, next to the architecture views and the roadmap.",
        "",
        "Requests the owner sends by voice or phone land in `.desk/inbox.md` as `- [ ]` lines: when you start work,",
        "read it, pick up what fits, and tick each line (`- [x]`) with a short note when done or turned into a feature.",
        "",
        f"Architecture views: `{INDEX}` lists the main modules and the views (system, subsystems, flows, sequences,",
        "states, data, contracts, classes, module graph, deploy, UI mocks, decision log, PRDs).",
    ]
    if has_views:
        lines += [
            "When you change code, update every view whose modules you touched, then run",
            f"`{views_cmd} generate .` and `{views_cmd} check .`; after the commit, `{views_cmd} stamp . <view ids>`",
            "and commit arch/views.yaml. A stale view means the feature is not done.",
        ]
    else:
        lines += ["This project has no views yet; offer the owner a first pass that drafts them from the code."]
    return "\n".join(lines)
