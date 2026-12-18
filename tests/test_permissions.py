import asyncio

import pytest
from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

from product_desk.permissions import DeskPermissionError, PermissionBroker, refuse_bypass
from product_desk.prefs import Prefs, PrefsError

CTX = ToolPermissionContext(tool_use_id="t")
QUESTION = {"questions": [{"question": "Which layout?", "header": "Layout", "multiSelect": False,
                           "options": [{"label": "Tabs", "description": ""}, {"label": "Split", "description": ""}]}]}


def broker(seen, timeout=5.0):
    async def announce(req):
        seen.append(req)
    return PermissionBroker("Proj", announce, timeout_s=timeout)


async def answered(b, seen, tool, data, then, ctx=CTX):
    """Start ask(), wait for its card, run `then(request)`, return the decision."""
    task = asyncio.ensure_future(b.ask(tool, data, ctx))
    while not seen:
        await asyncio.sleep(0.01)
    then(seen[-1])
    return await task


def test_timeout_denies():
    result = asyncio.run(broker([], timeout=0.05).ask("Bash", {"command": "rm x"}, CTX))
    assert isinstance(result, PermissionResultDeny) and "10 min" in result.message


def test_bypass_mode_refused(tmp_path):
    with pytest.raises(DeskPermissionError):
        refuse_bypass("bypassPermissions")
    path = tmp_path / "prefs.json"
    path.write_text('{"permission_mode": "bypassPermissions"}', encoding="utf-8")
    with pytest.raises(PrefsError, match="refused"):
        Prefs.load(path)


def test_first_answer_wins():
    seen, flags = [], []
    b = broker(seen)
    result = asyncio.run(answered(b, seen, "Edit", {"file_path": "a.py", "new_string": "x"},
                                  lambda r: flags.extend([b.answer(r.request_id, False), b.answer(r.request_id, True)])))
    assert flags == [True, False] and isinstance(result, PermissionResultDeny)
    assert b.pending_count() == 0


def test_question_shows_options():
    seen = []
    b = broker(seen)
    result = asyncio.run(answered(b, seen, "AskUserQuestion", QUESTION,
                                  lambda r: b.answer(r.request_id, True, answers={"Which layout?": "Split"})))
    assert seen[0].kind == "question" and [o["label"] for o in seen[0].questions[0]["options"]] == ["Tabs", "Split"]
    assert isinstance(result, PermissionResultAllow) and result.updated_input["answers"] == {"Which layout?": "Split"}


def test_question_answered_by_option_number():
    seen = []
    b = broker(seen)
    result = asyncio.run(answered(b, seen, "AskUserQuestion", QUESTION, lambda r: b.answer(r.request_id, True, "option:0")))
    assert result.updated_input["answers"] == {"Which layout?": "Tabs"}


def test_plan_approval():
    seen = []
    b = broker(seen)
    result = asyncio.run(answered(b, seen, "ExitPlanMode", {"plan": "1. do x"}, lambda r: b.answer(r.request_id, True)))
    assert seen[0].kind == "plan" and seen[0].plan == "1. do x" and isinstance(result, PermissionResultAllow)


def test_deny_all_on_stop():
    seen = []
    b = broker(seen)
    assert isinstance(asyncio.run(answered(b, seen, "Bash", {"command": "make"}, lambda r: b.deny_all())), PermissionResultDeny)


@pytest.mark.parametrize("command, asks", [
    ("git push origin main", True),
    ("git commit -m 'x'", True),
    ("git -C sub rebase main", True),
    ("cd x && git reset --hard", True),
    ("git branch -D old", True),
    ("git status", False),
    ("git log --oneline", False),
    ("echo pushing", False),
])
def test_git_push_asks_even_if_allowed(command, asks):
    out = asyncio.run(broker([]).git_guard({"tool_input": {"command": command}}, "t", None))
    if asks:
        assert out["hookSpecificOutput"]["permissionDecision"] == "ask"
    else:
        assert out == {}


def test_card_shows_target_not_contents():
    seen = []
    b = broker(seen)
    asyncio.run(answered(b, seen, "Write", {"file_path": "secret.txt", "content": "password=hunter2\nline"},
                         lambda r: b.answer(r.request_id, True),
                         ctx=ToolPermissionContext(tool_use_id="t", decision_reason="git guard")))
    card = seen[0].to_dict()
    assert card["target"] == "secret.txt" and card["summary"] == "2 lines" and card["reason"] == "git guard"
    assert "hunter2" not in str(card)


def test_ask_turn_denies_writes_without_asking():
    """spec-003 L5: in an Ask turn, Edit / Write are denied by can_use_tool (no card) and by the PreToolUse hook."""
    seen = []
    b = broker(seen)
    b.read_only = True
    for tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        result = asyncio.run(b.ask(tool, {"file_path": "a.md"}, CTX))
        assert isinstance(result, PermissionResultDeny) and "Ask turn" in result.message
        hook = asyncio.run(b.ask_turn_guard({"tool_name": tool, "tool_input": {"file_path": "a.md"}}, "t", None))
        assert hook["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert seen == []                                  # the owner was never asked
    b.read_only = False
    assert asyncio.run(b.ask_turn_guard({"tool_name": "Edit", "tool_input": {}}, "t", None)) == {}
    result = asyncio.run(answered(b, seen, "Edit", {"file_path": "a.md"}, lambda r: b.answer(r.request_id, True)))
    assert isinstance(result, PermissionResultAllow)   # outside an Ask turn, Edit asks as before
