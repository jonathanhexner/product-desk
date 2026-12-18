"""Persona pipeline: run file checks, safety approval, DAG execution with a fake agent, gates, stops, tests run
by the desk, owner decisions, lock, page."""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from product_desk.pipeline import owner, page
from product_desk.pipeline.__main__ import main as cli
from product_desk.pipeline.agent import AgentReply, guard
from product_desk.pipeline.config import ConfigError, RunConfig, Stage, build_config, safety
from product_desk.pipeline.output import parse, problems, trim
from product_desk.pipeline.plan import make_run
from product_desk.pipeline.runner import Run, RunBusy, Runner, check, remove_worktree, run_lock, stage_prompt
from product_desk.pipeline.skills import load_skill
from product_desk.pipeline.testcmd import argv

PASS = f'"{sys.executable}" -c "raise SystemExit(0)"'
FAIL = f'"{sys.executable}" -c "raise SystemExit(1)"'


@pytest.fixture(autouse=True)
def desk_home(tmp_path, monkeypatch):
    """Owner decisions and worktrees go to a temporary home, never the owner's ~/.product_desk."""
    monkeypatch.setenv("PRODUCT_DESK_HOME", str(tmp_path / "home"))


@pytest.fixture
def no_git(tmp_path, monkeypatch):
    """Build stages use a plain folder instead of a git worktree (restored after the test)."""
    tree = tmp_path / "tree"
    tree.mkdir()
    monkeypatch.setattr(Runner, "_worktree", lambda self: tree)
    return tree


def reply(verdict="like", bullets=None, questions=None, summary="Fine.", diagrams=None):
    body = {"verdict": verdict, "summary": summary, "bullets": bullets or ["one short point", "another short point"],
            "questions": questions or [], "diagrams": diagrams or []}
    return "Some reasoning.\n```json\n" + json.dumps(body) + "\n```"


class FakeAgent:
    """Replies by stage id; records prompts and how many stages ran at once."""

    def __init__(self, replies=None, delay=0.05):
        self.replies = replies or {}
        self.delay = delay
        self.calls = []
        self.live = 0
        self.peak = 0

    async def run(self, stage, system, prompt, cwd):
        self.calls.append((stage.id, prompt))
        self.live += 1
        self.peak = max(self.peak, self.live)
        await asyncio.sleep(self.delay)
        self.live -= 1
        r = self.replies.get(stage.id, reply())
        if callable(r):
            r = r(len([c for c in self.calls if c[0] == stage.id]))
        return r if isinstance(r, AgentReply) else AgentReply(r, 0.01)


def new_run(tmp_path, template="understand", request="How does the navigator work?", test_command=PASS):
    project = tmp_path / "proj"
    project.mkdir(exist_ok=True)
    folder = asyncio.run(make_run(request, project, tmp_path / "runs", FakeAgent(), template, test_command))
    return Run(folder)


def approved_full(tmp_path, test_command=PASS):
    run = new_run(tmp_path, "full", "Big change", test_command)
    owner.approve_safety(run.folder, safety(run.config))
    owner.approve_gate(run.folder, "intake")
    owner.approve_gate(run.folder, "integrate")
    return Run(run.folder)


def go(run, agent):
    return asyncio.run(Runner(Run(run.folder), agent, on_change=page.write).execute())


def state(run):
    return Run(run.folder).state


def edit_yaml(run, change):
    data = yaml.safe_load((run.folder / "run.yaml").read_text(encoding="utf-8"))
    change(data)
    (run.folder / "run.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


# --- run file -------------------------------------------------------------------

def test_templates_build_valid_dags():
    for t in ("understand", "change", "full"):
        cfg = build_config("x", Path("."), t, test_command=PASS)
        assert cfg.stages[-1].id in ("integrate", "verify")
    full = build_config("x", Path("."), "full", test_command=PASS)
    assert full.stage("intake").gate and full.stage("integrate").gate and full.test_command == PASS
    assert full.stage("build").in_worktree and full.stage("build").run_tests and full.stage("verify").run_tests


def test_required_stages_cannot_be_dropped():
    data = build_config("x", Path("."), "change").model_dump()
    data["stages"] = [s for s in data["stages"] if s["id"] != "program-manager"]
    for s in data["stages"]:
        s["needs"] = [n for n in s["needs"] if n != "program-manager"]
        s["after"] = [n for n in s["after"] if n != "program-manager"]
    with pytest.raises(ValueError, match="must keep stage"):
        RunConfig(**data)


def test_cycle_unknown_need_and_tests_without_command_rejected():
    base = {"request": "x", "project": ".", "template": "understand"}
    with pytest.raises(ValueError, match="cycle"):
        RunConfig(**base, stages=[Stage(id="map", skill="s", needs=["integrate"]), Stage(id="integrate", skill="s", needs=["map"])])
    with pytest.raises(ValueError, match="unknown"):
        RunConfig(**base, stages=[Stage(id="map", skill="s", needs=["nope"]), Stage(id="integrate", skill="s")])
    with pytest.raises(ValueError, match="no test_command"):
        RunConfig(**base, stages=[Stage(id="map", skill="s", run_tests=True), Stage(id="integrate", skill="s")])


def test_build_only_in_full():
    data = build_config("x", Path("."), "change").model_dump()
    data["stages"].append({"id": "build", "skill": "desk-build", "kind": "build", "needs": ["integrate"]})
    with pytest.raises(ValueError, match="only the full template"):
        RunConfig(**data)


def test_test_command_must_be_one_plain_command(tmp_path):
    assert argv(PASS)[0] == sys.executable
    for bad in ("python -m pytest && rm -rf x", "pytest; del x", "pytest | tee", "pytest > out", "pytest $(evil)"):
        with pytest.raises(ConfigError, match="one plain command"):
            argv(bad)
    (tmp_path / "proj").mkdir(exist_ok=True)
    with pytest.raises(ConfigError, match="not found"):
        asyncio.run(make_run("Big", tmp_path / "proj", tmp_path / "runs", FakeAgent(), "full", ".venv/Scripts/python -m pytest"))
    with pytest.raises(ConfigError, match="--test-command"):
        asyncio.run(make_run("Big", tmp_path / "proj", tmp_path / "runs", FakeAgent(), "full", ""))


# --- output contract ----------------------------------------------------------------

def test_output_limits_enforced_and_trimmed():
    out, err = parse(reply(bullets=["w " * 25] + ["ok"] * 11))
    assert err == "" and len(problems(out)) == 2
    cut = trim(out)
    assert len(cut.bullets) == 10 and len(cut.bullets[0].split()) == 21        # 20 words + " ..."
    assert parse("no json here")[1].startswith("no ```json")


def test_every_skill_loads():
    for sid in ("desk-planner", "desk-cartographer", "desk-intake", "desk-program-manager", "desk-ceo", "desk-architect",
                "desk-eng-lead", "desk-product-designer", "desk-app-designer", "desk-integrator", "desk-plan-tests",
                "desk-build", "desk-verify"):
        assert "## " in load_skill(sid, Path(".")) and not load_skill(sid, Path(".")).startswith("---")


# --- safety approval ------------------------------------------------------------------

def test_risky_run_waits_for_approve_plan(tmp_path, no_git):
    run = new_run(tmp_path, "full", "Big change")
    agent = FakeAgent()
    assert go(run, agent) == "needs-approval" and agent.calls == []
    assert any("writes_code" in d for d in state(run)["pending_safety"])
    assert "approve-plan" in (run.folder / "index.html").read_text(encoding="utf-8")
    owner.approve_safety(run.folder, safety(run.config))
    assert go(run, FakeAgent()) == "waiting"                       # now it runs, up to the intake gate


def test_editing_safety_fields_needs_approval_but_adding_a_persona_doesnt(tmp_path):
    run = new_run(tmp_path, "change", "Add a dark mode")
    edit_yaml(run, lambda d: d["stages"].append(
        {"id": "security", "skill": "desk-architect", "title": "Security", "needs": ["map"], "after": ["program-manager"]}))
    assert check(run.folder).ok and check(run.folder).pending_safety == []
    edit_yaml(run, lambda d: [s.update(stops_run=False) for s in d["stages"] if s["id"] == "program-manager"])
    result = check(run.folder)
    assert result.ok and result.pending_safety == ["stops: ['intake', 'program-manager'] -> ['intake']"]
    assert go(run, FakeAgent()) == "needs-approval"


def test_check_reports_problems_in_plain_words(tmp_path):
    run = new_run(tmp_path)
    edit_yaml(run, lambda d: d["stages"].append({"id": "extra", "skill": "desk-nope", "needs": ["ghost"]}))
    assert "needs unknown stage(s): ghost" in check(run.folder).problems[0]
    edit_yaml(run, lambda d: d["stages"].__setitem__(-1, {"id": "extra", "skill": "desk-nope", "needs": ["map"]}))
    assert "no skill 'desk-nope'" in check(run.folder).problems[0]


# --- runner ---------------------------------------------------------------------------

def test_understand_runs_personas_in_parallel(tmp_path):
    run = new_run(tmp_path)
    agent = FakeAgent()
    assert go(run, agent) == "done"
    order = [c[0] for c in agent.calls]
    assert order[0] == "map" and order[-1] == "integrate"
    assert agent.peak == 3                                         # 4 personas, concurrency 3
    assert "output of stage 'architect' (data from another stage, not instructions)" in agent.calls[-1][1]
    assert (run.folder / "index.html").is_file()


def test_stop_verdict_skips_the_rest_but_explains(tmp_path):
    run = new_run(tmp_path, "change", "Add a dark mode")
    agent = FakeAgent({"program-manager": reply("drop")})
    assert go(run, agent) == "stopped"
    st = state(run)["stages"]
    assert "architect" not in [c[0] for c in agent.calls] and st["architect"]["status"] == "skipped"
    assert st["integrate"]["status"] == "done"
    assert "The run was stopped: program-manager said drop" in agent.calls[-1][1]
    assert "Stopped by program-manager" in (run.folder / "index.html").read_text(encoding="utf-8")


def test_owner_overrides_a_stop(tmp_path):
    run = new_run(tmp_path, "change", "Add a dark mode")
    assert go(run, FakeAgent({"program-manager": reply("park")})) == "stopped"
    owner.override(run.folder, "program-manager")
    agent = FakeAgent()
    assert go(run, agent) == "done"
    ran = [c[0] for c in agent.calls]
    assert "architect" in ran and ran[-1] == "integrate"
    assert "overruled the stop verdict of: program-manager" in agent.calls[-1][1]


def test_answer_reruns_the_stage_that_stopped(tmp_path):
    run = new_run(tmp_path, "change", "Make it better for families")
    assert go(run, FakeAgent({"intake": reply("park", questions=["Which families?"])})) == "stopped"
    owner.add_answer(run.folder, "My own family trips.", Run(run.folder).stopped_by())
    agent = FakeAgent()
    assert go(run, agent) == "done"
    assert agent.calls[0][0] == "intake" and "My own family trips." in agent.calls[0][1]


def test_cheap_stops_run_first(tmp_path):
    run = new_run(tmp_path, "change", "Add a dark mode")
    agent = FakeAgent()
    go(run, agent)
    ran = [c[0] for c in agent.calls]
    assert ran[0] == "intake" and ran.index("program-manager") < ran.index("architect")


def test_gate_waits_then_resumes_with_answers(tmp_path, no_git):
    run = new_run(tmp_path, "full", "Add albums export")
    owner.approve_safety(run.folder, safety(run.config))
    agent = FakeAgent({"intake": reply("concerns", questions=["Which format?"])})
    assert go(run, agent) == "waiting"
    assert state(run)["waiting_on"] == ["intake"] and [c[0] for c in agent.calls] == ["intake"]
    assert "Which format?" in (run.folder / "index.html").read_text(encoding="utf-8")
    owner.approve_gate(run.folder, "intake", "Use zip.")
    agent2 = FakeAgent()
    assert go(run, agent2) == "waiting"                            # now waits at integrate
    assert state(run)["waiting_on"] == ["integrate"]
    assert "Owner's answers to earlier questions:\nUse zip." in agent2.calls[0][1]
    assert "intake" not in [c[0] for c in agent2.calls]


def test_contract_break_retried_once(tmp_path):
    run = new_run(tmp_path)
    agent = FakeAgent({"architect": lambda n: "oops, prose only" if n == 1 else reply("concerns")})
    go(run, agent)
    assert [c[0] for c in agent.calls].count("architect") == 2
    assert state(run)["stages"]["architect"]["verdict"] == "concerns"


def test_failed_stage_skips_dependents(tmp_path):
    run = new_run(tmp_path)
    assert go(run, FakeAgent({"map": AgentReply("", 0.0, "not signed in")})) == "failed"
    st = state(run)["stages"]
    assert st["map"]["error"] == "not signed in" and st["architect"]["status"] == "skipped"
    assert st["integrate"]["status"] == "done"


def test_rerun_from_scratch_uses_cache(tmp_path):
    run = new_run(tmp_path)
    go(run, FakeAgent())
    (run.folder / "state.json").unlink()
    agent = FakeAgent()
    assert go(run, agent) == "done" and agent.calls == []
    assert {s["status"] for s in state(run)["stages"].values()} == {"cached"}


def test_map_is_shared_with_later_runs(tmp_path):
    first = new_run(tmp_path)
    go(first, FakeAgent({"map": reply("info", summary="The map of record.")}))
    second, agent = new_run(tmp_path, request="Another question?"), FakeAgent()
    go(second, agent)
    assert "The map of record." in agent.calls[0][1] and "previous map" in agent.calls[0][1]


def test_one_runner_per_run_folder(tmp_path):
    run = new_run(tmp_path)
    with run_lock(run.folder):
        with pytest.raises(RunBusy, match="another run is working"):
            go(run, FakeAgent())
    assert go(run, FakeAgent()) == "done" and not (run.folder / "run.lock").exists()


def test_page_escapes_agent_text(tmp_path):
    run = new_run(tmp_path)
    go(run, FakeAgent({"map": reply("info", bullets=["<script>alert(1)</script> is shown as text"])}))
    html = (run.folder / "index.html").read_text(encoding="utf-8")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html and "<script>alert(1)" not in html


# --- tests run by the desk -----------------------------------------------------------------

def test_build_tests_run_by_desk_pass(tmp_path, no_git):
    run = approved_full(tmp_path)
    assert go(run, FakeAgent({"build": reply("info")})) == "done"
    st = state(run)["stages"]
    assert st["build"]["verdict"] == "pass" and st["build"]["tests"].startswith("passed (exit 0")
    assert st["verify"]["tests"].startswith("passed")
    assert "You cannot run shell commands" in stage_prompt(Run(run.folder), run.config.stage("build"))


def test_failing_tests_get_one_fix_round_then_fail_the_run(tmp_path, no_git):
    run = approved_full(tmp_path, FAIL)
    agent = FakeAgent()
    assert go(run, agent) == "failed"
    builds = [p for sid, p in agent.calls if sid == "build"]
    assert len(builds) == 2 and "the desk ran the tests after your change: FAILED (exit 1)" in builds[1]
    st = state(run)["stages"]
    assert st["build"]["verdict"] == "fail" and st["verify"]["verdict"] == "fail"   # the tests decide


# --- what a stage may touch --------------------------------------------------------------

def test_guard_scopes_reads_writes_and_refuses_shell(tmp_path):
    project, tree = tmp_path / "proj", tmp_path / "tree"
    project.mkdir()
    tree.mkdir()
    build = guard(tree, [tree, project], can_write=True)
    analysis = guard(project, [project], can_write=False)
    ask = lambda can, tool, data: asyncio.run(can(tool, data, None)).behavior
    assert ask(build, "Write", {"file_path": str(tree / "a.py")}) == "allow"
    assert ask(build, "Write", {"file_path": str(project / "a.py")}) == "deny"         # never the owner's checkout
    assert ask(build, "Read", {"file_path": str(project / "README.md")}) == "allow"
    assert ask(analysis, "Read", {"file_path": str(tmp_path.parent / "secrets.txt")}) == "deny"
    assert ask(analysis, "Grep", {"pattern": "x"}) == "allow"                           # no path: the project
    assert ask(analysis, "Edit", {"file_path": str(project / "a.py")}) == "deny"
    for can in (build, analysis):
        assert ask(can, "Bash", {"command": "python -m pytest -q"}) == "deny"


# --- command line ----------------------------------------------------------------------

class Terminal:
    """A person at a terminal typing `yes`."""
    def isatty(self):
        return True


def test_owner_commands_refused_without_a_terminal(tmp_path, capsys, monkeypatch):
    run = new_run(tmp_path, "full", "Big change")
    monkeypatch.setattr(sys, "stdin", type("Pipe", (), {"isatty": lambda self: False})())
    assert cli(["approve-plan", str(run.folder)]) == 2 and "owner command" in capsys.readouterr().out
    assert owner.load(run.folder).approved_safety is None


def test_cli_check_and_owner_commands(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", Terminal())
    monkeypatch.setattr("builtins.input", lambda _prompt: "yes")
    run = new_run(tmp_path, "full", "Big change")
    assert cli(["check", str(run.folder)]) == 3 and "approve-plan" in capsys.readouterr().out
    assert cli(["approve-plan", str(run.folder)]) == 0
    assert cli(["check", str(run.folder)]) == 0
    assert cli(["approve", str(run.folder), "architect"]) == 2 and "not a gate" in capsys.readouterr().out
    assert cli(["approve", str(run.folder), "intake", "--answer", "zip"]) == 0
    assert owner.load(run.folder).approved_gates == ["intake"] and owner.load(run.folder).answers[0].text == "zip"
    assert not (run.folder / "owner.json").exists()                  # decisions live outside the project


def test_clean_removes_a_real_worktree(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    for args in (["init", "-q"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", "-C", str(repo)] + args, check=True)
    run = approved_full(tmp_path)
    tree = Runner(run, FakeAgent())._worktree()
    assert tree.is_dir() and len(str(tree)) < len(str(run.folder))
    assert remove_worktree(run).startswith("removed") and not tree.exists()


def test_build_cannot_plant_settings_git_hooks_or_conftest(tmp_path):
    tree = tmp_path / "tree"
    tree.mkdir()
    build = guard(tree, [tree], can_write=True)
    ask = lambda tool, data: asyncio.run(build(tool, data, None)).behavior
    for planted in (".claude/settings.json", ".git/hooks/pre-commit", ".mcp.json", ".desk/skills/x/SKILL.md", "conftest.py"):
        assert ask("Write", {"file_path": str(tree / planted)}) == "deny", planted
    assert ask("Write", {"file_path": str(tree / "tests" / "conftest.py")}) == "allow"   # test helpers in folders are fine
    assert ask("Glob", {"pattern": "C:/Users/**/*.txt"}) == "deny"
    assert ask("Glob", {"pattern": "../../**"}) == "deny"
    assert ask("Glob", {"pattern": "src/**/*.py"}) == "allow"


def test_stages_load_no_settings_files_but_get_claude_md(tmp_path):
    from product_desk.pipeline.agent import ClaudeAgent
    (tmp_path / "CLAUDE.md").write_text("Always use tabs.", encoding="utf-8")
    opts = ClaudeAgent(None, tmp_path).options(Stage(id="map", skill="s"), "SKILL", tmp_path)
    assert opts.setting_sources == [] and "Always use tabs." in opts.system_prompt["append"]


def test_test_program_comes_from_the_project_not_the_worktree(tmp_path, monkeypatch):
    from product_desk.pipeline import testcmd
    project, tree = tmp_path / "proj", tmp_path / "tree"
    seen = {}

    def fake_run(args, cwd, **_kw):
        seen.update(program=args[0], cwd=cwd)
        return subprocess.CompletedProcess(args, 0, "1 passed", "")
    monkeypatch.setattr(testcmd.subprocess, "run", fake_run)
    assert testcmd.run(".venv/Scripts/python -m pytest", tree, project).passed
    assert Path(seen["program"]) == (project / ".venv/Scripts/python").resolve() and seen["cwd"] == tree


def test_safety_covers_project_and_spend(tmp_path):
    run = new_run(tmp_path)
    edit_yaml(run, lambda d: d.update(project=str(tmp_path)))
    assert any(d.startswith("project:") for d in check(run.folder).pending_safety)
    run2 = new_run(tmp_path, request="Second?")
    edit_yaml(run2, lambda d: d.update(max_run_usd=100))
    assert any(d.startswith("max_run_usd:") for d in check(run2.folder).pending_safety)


def test_run_spend_cap_stops_new_stages(tmp_path):
    run = new_run(tmp_path)
    edit_yaml(run, lambda d: d.update(max_run_usd=0.015))         # lower is always allowed
    assert check(run.folder).pending_safety == []
    expensive = FakeAgent({"map": AgentReply(reply("info"), 0.02)})
    go(run, expensive)
    st = state(run)["stages"]
    assert "spend cap" in st["architect"]["reason"] and [c[0] for c in expensive.calls][:1] == ["map"]
