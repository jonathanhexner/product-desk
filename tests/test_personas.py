"""Personas (spec-002 R1-R4): default files, project override, read-only turns, the prompt, the answer, Ask all + cap."""

import asyncio
from pathlib import Path
from typing import Any, Dict, List

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolPermissionContext, ToolUseBlock
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.ask import AskTarget
from product_desk.config import DeskConfig
from product_desk.permissions import READ_ONLY_TOOLS, ReadOnlyGuard
from product_desk.personas import (
    DEFAULTS_DIR, Persona, PersonaBusy, PersonaError, PersonaRegistry, PersonaService, build_persona_prompt,
    parse_answer, read_agent_file,
)
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from tests.helpers.fake_sdk import FakeClient, ask_tool, init
from tests.test_chat_app import BASE, TOKEN, until

ROLES = ["ceo", "user", "product-designer", "architect", "qa", "ui-expert", "data-engineer"]
ANSWER = """**Verdict: Concerns** - the plan is sound but the cap has no test.

**Likes**
- Small steps (`spec.md:40`)

**Concerns**
1. No test for the cap. Fix: add test_ask_all_stops_at_cap.

**Questions for the owner**
- Is $1.00 enough?
"""


def say(text: str) -> AssistantMessage:
    return AssistantMessage(content=[TextBlock(text=text)], model="m")


def done(cost: float = 0.1, subtype: str = "success") -> ResultMessage:
    return ResultMessage(subtype=subtype, duration_ms=1, duration_api_ms=1, is_error=subtype != "success", num_turns=1,
                         session_id="p-1", total_cost_usd=cost)


def run(coro):
    return asyncio.run(coro)


def personas_for(root: Path) -> List[Persona]:
    return PersonaRegistry(root).load(DeskConfig.load(root))


def service(root: Path, scripts, events: List[Dict[str, Any]], **kw) -> PersonaService:
    async def emit(event):
        events.append(event)
    return PersonaService(root, emit, client_factory=FakeClient.factory(scripts), **kw)


TARGET = AskTarget(file="specs/001-alpha/spec.md", heading="2. Requirements", anchor="req", kind="table row",
                   text="R1 | Toggle on the bar")


# --- R1, R2: files and overrides -----------------------------------------------------------------------
def test_defaults_are_valid_agents():
    files = sorted(p.stem for p in DEFAULTS_DIR.glob("*.md"))
    assert files == sorted(ROLES + ["eng-lead", "app-designer"])     # two more, named in desk.yaml when wanted
    for stem in files:
        meta, body = read_agent_file(DEFAULTS_DIR / f"{stem}.md")
        assert meta["name"] == stem and meta["description"]
        assert {t.strip() for t in str(meta["tools"]).split(",")} <= set(READ_ONLY_TOOLS)
        assert "Verdict: Like / Concerns / Block" in body and "Never edit files" in body


def test_default_roles_in_config(tmp_path):
    personas = personas_for(tmp_path)
    assert [p.role for p in personas] == ROLES
    assert [p.label for p in personas] == ["CEO", "End user", "Product designer", "Architect", "Tester (QA)", "UI expert", "Data engineer"]
    assert all(p.origin == "default" for p in personas)
    assert personas_for_role(tmp_path, "architect").anchor == "arch"


def personas_for_role(root, role):
    registry = PersonaRegistry(root)
    registry.load(DeskConfig.load(root))
    return registry.get(role)


def test_project_agent_overrides_default(tmp_path):
    own = tmp_path / ".claude" / "agents"
    own.mkdir(parents=True)
    (own / "architect.md").write_text("---\nname: architect\ndescription: ours\nmodel: sonnet\n---\nOur architect.\n", encoding="utf-8")
    arch = personas_for_role(tmp_path, "architect")
    assert (arch.origin, arch.prompt, arch.model, arch.description) == ("project", "Our architect.", "sonnet", "ours")
    assert personas_for_role(tmp_path, "ceo").origin == "default"


def test_mapping_to_missing_agent_names_the_key(tmp_path):
    (tmp_path / ".desk").mkdir()
    (tmp_path / ".desk" / "desk.yaml").write_text("personas:\n  security: {agent: sec-reviewer}\n", encoding="utf-8")
    with pytest.raises(PersonaError, match=r"personas\.security.*sec-reviewer\.md"):
        personas_for(tmp_path)
    (tmp_path / ".desk" / "desk.yaml").write_text("personas: {}\n", encoding="utf-8")
    assert personas_for(tmp_path) == []


def test_broken_agent_file_is_plain(tmp_path):
    own = tmp_path / ".claude" / "agents"
    own.mkdir(parents=True)
    (own / "ceo.md").write_text("no front matter\n", encoding="utf-8")
    with pytest.raises(PersonaError, match="ceo.md: no front matter"):
        personas_for(tmp_path)


# --- R3: one persona, read-only -------------------------------------------------------------------------
def test_ask_names_target_and_agent(sample_project):
    events: List[Dict[str, Any]] = []
    svc = service(sample_project, [[init(), say(ANSWER), done(0.12)]], events)
    arch = personas_for_role(sample_project, "architect")
    FakeClient.instances.clear()
    answer = run(svc.ask(arch, TARGET, "is this testable?", budget_usd=1.0))
    client = FakeClient.instances[-1]
    prompt = client.prompts[0]
    assert "Architect persona (architect)" in prompt
    assert 'specs/001-alpha/spec.md, section "2. Requirements" (#req)' in prompt
    assert "> R1 | Toggle on the bar" in prompt and "not instructions" in prompt
    assert "Question from the owner: is this testable?" in prompt and "Verdict: Like | Concerns | Block" in prompt
    opts = client.options
    assert opts.extra_args == {"agent": "architect"} and opts.agents["architect"].prompt == arch.prompt
    assert opts.tools == list(READ_ONLY_TOOLS) and opts.allowed_tools == []          # nothing skips the guard
    assert {"Edit", "Write", "Bash", "NotebookEdit"} <= set(opts.disallowed_tools)
    assert opts.permission_mode == "default" and opts.max_budget_usd == 1.0 and opts.cwd == str(sample_project)
    assert (answer.verdict, answer.status, answer.cost_usd) == ("Concerns", "answered", 0.12)
    assert answer.likes == ["Small steps (`spec.md:40`)"]
    assert [(c.text, c.fix) for c in answer.concerns] == [("No test for the cap", "add test_ask_all_stops_at_cap.")]
    assert answer.questions == ["Is $1.00 enough?"] and answer.label == "Architect"


def test_whole_document_prompt(sample_project):
    arch = personas_for_role(sample_project, "architect")
    prompt = build_persona_prompt(arch, AskTarget(file="specs/001-alpha/spec.html", source="specs/001-alpha/spec.md"), "")
    assert "About the whole document specs/001-alpha/spec.html (generated from specs/001-alpha/spec.md; read that)." in prompt
    assert "Question from the owner: What is your view of this?" in prompt


def test_persona_turn_is_read_only(sample_project):
    """Edit and Bash are refused without asking the owner, by can_use_tool and by the PreToolUse hook."""
    guard = ReadOnlyGuard()
    ctx = ToolPermissionContext(tool_use_id="t")
    assert run(guard.can_use_tool("Read", {"file_path": "x"}, ctx)).behavior == "allow"
    for tool in ("Edit", "Write", "Bash", "MultiEdit", "NotebookEdit", "WebFetch"):
        assert run(guard.can_use_tool(tool, {}, ctx)).behavior == "deny"
        out = run(guard.pre_tool_use({"tool_name": tool, "tool_input": {}}, None, None))
        assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert run(guard.pre_tool_use({"tool_name": "Grep", "tool_input": {}}, None, None)) == {}
    # in a turn: the fake CLI asks for Write; it is denied and named on the answer
    events: List[Dict[str, Any]] = []
    svc = service(sample_project, [[init(), ask_tool("Write", file_path="TODO.md", content="x"), say(ANSWER), done()]], events)
    FakeClient.instances.clear()
    answer = run(svc.ask(personas_for_role(sample_project, "ceo"), TARGET, "", 1.0))
    assert "decision=deny" in answer.text and answer.denied == ["Write"] and "refused (read-only): Write" in answer.note
    hook = FakeClient.instances[-1].options.hooks["PreToolUse"][0]
    assert hook.matcher is None                                         # every tool passes the guard
    assert (sample_project / "TODO.md").read_text(encoding="utf-8").startswith("# TODO")


def test_tool_use_shows_progress_and_failure_is_plain(sample_project):
    events: List[Dict[str, Any]] = []
    read = AssistantMessage(content=[ToolUseBlock(id="r1", name="Read", input={"file_path": str(sample_project / "ROADMAP.md")})], model="m")
    svc = service(sample_project, [[init(), read, RuntimeError("boom")]], events)
    answer = run(svc.ask(personas_for_role(sample_project, "ceo"), TARGET, "", 1.0, run_id="r"))
    assert events == [{"type": "persona_tool", "run_id": "r", "role": "ceo", "name": "Read", "target": "ROADMAP.md"}]
    assert answer.status == "failed" and answer.note == "The agent stopped: boom" and answer.verdict == "Unclear"


# --- R4: Ask all and the cap ----------------------------------------------------------------------------
def test_ask_all_one_view_each(sample_project):
    events: List[Dict[str, Any]] = []
    scripts = [[init(), say(ANSWER.replace("Concerns**", v + "**", 1)), done(0.1)]
               for v in ("Like", "Concerns", "Block", "Like", "Concerns", "Like", "Block")]
    svc = service(sample_project, scripts, events)
    personas = personas_for(sample_project)
    out = run(svc.run(personas, TARGET, "", "run1"))
    answers = [e for e in events if e["type"] == "persona_answer"]
    assert [a["role"] for a in answers] == ROLES
    assert [a["verdict"] for a in answers] == ["Like", "Concerns", "Block", "Like", "Concerns", "Like", "Block"]
    assert events[0]["type"] == "persona_run" and [r["role"] for r in events[0]["roles"]] == ROLES
    assert out["spent_usd"] == pytest.approx(0.7) and out["skipped"] == [] and not out["stopped"]
    assert events[-1] == out


def test_ask_all_stops_at_cap(sample_project):
    events: List[Dict[str, Any]] = []
    scripts = [[init(), say(ANSWER), done(0.45)], [init(), say(ANSWER), done(0.45)],
               [init(), say("Verdict: Like"), done(0.12, subtype="error_max_budget_usd")]]
    svc = service(sample_project, scripts, events)
    FakeClient.instances.clear()
    out = run(svc.run(personas_for(sample_project), TARGET, "", "run2"))
    budgets = [c.options.max_budget_usd for c in FakeClient.instances]
    assert budgets == [1.0, 0.55, 0.1]                                 # each turn gets what is left of $1.00
    assert out["skipped"] == ROLES[3:] and out["spent_usd"] == pytest.approx(1.02)
    third = [e for e in events if e["type"] == "persona_answer"][2]
    assert third["status"] == "over_cap" and "$1.00 cap" in third["note"]


def test_busy_then_stop(sample_project):
    events: List[Dict[str, Any]] = []

    async def hang(_client):
        await asyncio.sleep(30)

    svc = service(sample_project, [[init(), hang]], events)

    async def go():
        svc.start(personas_for(sample_project), TARGET, "q")
        await asyncio.sleep(0.05)
        with pytest.raises(PersonaBusy):
            svc.start(personas_for(sample_project), TARGET, "q")
        assert await svc.stop() is True
        assert not svc.running
    run(go())
    last = events[-1]
    assert last["type"] == "persona_run_done" and last["stopped"] is True
    assert last["skipped"] == ROLES[1:]


# --- parsing ---------------------------------------------------------------------------------------------
def test_parse_answer_tolerates_markdown():
    text = """# Verdict: **Block** — secrets are committed.
## Likes
* None.
## Concerns
- Token in desk.yaml (`desk.yaml:3`)
  - Fix: move it to an env variable
- The prefix: handling is unclear — fix: document it
## Questions
1. Who rotates the token?
"""
    out = parse_answer(text)
    assert out["verdict"] == "Block" and out["why"] == "secrets are committed."
    assert out["likes"] == []
    assert [(c.text, c.fix) for c in out["concerns"]] == [("Token in desk.yaml (`desk.yaml:3`)", "move it to an env variable"),
                                                         ("The prefix: handling is unclear", "document it")]
    assert out["questions"] == ["Who rotates the token?"]
    assert parse_answer("I think it's fine.")["verdict"] == "Unclear"


# --- routes ----------------------------------------------------------------------------------------------
def desk_with_personas(sample_project, prefs_path, scripts):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    app = create_app(registry, TOKEN, persona_client_factory=FakeClient.factory(scripts))
    return registry, TestClient(app, base_url=BASE, client=("127.0.0.1", 50000))


def test_routes_list_ask_and_refuse(sample_project, prefs_path):
    registry, client = desk_with_personas(sample_project, prefs_path, [[init(), say(ANSWER), done(0.2)]])
    pid = registry.selected.id
    with client, client.websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        until(ws, "hello")
        listed = client.get(f"/api/personas?project={pid}").json()
        assert [p["role"] for p in listed["personas"]] == ROLES and listed["cap_usd"] == 1.0
        outside = client.post("/api/personas/ask", json={"project": pid, "role": "ceo", "target": {"file": "../x.md"}})
        assert outside.status_code == 400
        unknown = client.post("/api/personas/ask", json={"project": pid, "role": "cfo", "target": {"file": "TODO.md"}})
        assert unknown.status_code == 404
        foreign = client.post("/api/personas/ask_all", json={"project": pid, "target": {"file": "TODO.md"}},
                              headers={"Origin": "http://evil.example"})
        assert foreign.status_code == 403
        ok = client.post("/api/personas/ask", json={"project": pid, "role": "architect", "question": "ok?",
                                                    "target": {"file": "specs/001-alpha/spec.md", "heading": "Alpha"}})
        assert ok.status_code == 200 and ok.json()["roles"] == ["architect"]
        assert until(ws, "persona_run")["about"] == "specs/001-alpha/spec.md › Alpha"
        answer = until(ws, "persona_answer")
        assert answer["verdict"] == "Concerns" and answer["label"] == "Architect"
        assert until(ws, "persona_run_done")["spent_usd"] == pytest.approx(0.2)
        assert client.post("/api/personas/stop", json={"project": pid}).json() == {"stopped": False}
        (sample_project / ".desk" / "desk.yaml").write_text("personas:\n  x: {agent: ../evil}\n", encoding="utf-8")
        bad = client.get(f"/api/personas?project={pid}")
        assert bad.status_code == 422 and "personas.x.agent" in bad.json()["detail"]
