"""spec-006 the voice door: tools over the owner's projects, and the MCP endpoint behind a secret path."""

import json

import pytest
from starlette.testclient import TestClient

from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from product_desk.voice import INBOX, VoiceDesk, build_server, voice_secret

SECRET = "s3cret-path-token"
HOST = "pc.tailnet.ts.net"


@pytest.fixture
def registry(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    return registry


@pytest.fixture
def desk(registry):
    return VoiceDesk(registry)


def test_project_status_reads_feature_pages(desk):
    text = desk.project_status("sample")
    assert "Search the notes" in text and "Step 5 of 9: Code reviewed" in text
    assert "Next, you: Try a search on your phone" in text and "2 decision(s) waiting" in text


def test_open_decisions_lists_options_with_recommended(desk):
    text = desk.open_decisions()
    assert "decision d1: Show results as you type?" in text and "option live: As you type (recommended)" in text


def test_answer_by_spoken_label_maps_to_option_id(desk, sample_project):
    assert "Saved" in desk.answer_decision("Sample", "002-search", "d2", "No")
    saved = json.loads((sample_project / ".desk/status/002-search.answers.json").read_text(encoding="utf-8"))
    assert saved["d2"]["choice"] == "no" and saved["d2"]["note"] == "(by voice)"
    assert "d2" not in desk.open_decisions("Sample")


def test_add_request_appends_to_inbox(desk, sample_project):
    desk.add_request("sample", "make   the search  faster")
    desk.add_request("sample", "dark mode")
    text = (sample_project / INBOX).read_text(encoding="utf-8")
    assert text.count("- [ ] ") == 2 and "(voice) make the search faster" in text


def test_unknown_project_is_plain(desk):
    with pytest.raises(Exception, match="no project called 'nope'; projects: Sample"):
        desk.project("nope")


def test_voice_secret_is_kept(tmp_path):
    path = tmp_path / "secrets.json"
    assert voice_secret(path) == voice_secret(path) and len(voice_secret(path)) > 30


def rpc(client, method, params=None, host=HOST):
    return client.post(f"/voice/{SECRET}/mcp", headers={"host": host, "accept": "application/json, text/event-stream",
                                                         "content-type": "application/json"},
                       json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


def test_mcp_endpoint_lists_and_calls_tools(desk):
    with TestClient(build_server(desk, SECRET, [HOST])) as c:
        tools = rpc(c, "tools/list").json()["result"]["tools"]
        names = {t["name"] for t in tools}
        assert names == {"list_projects", "project_status", "whats_new", "open_decisions", "answer_decision", "add_request"}
        r = rpc(c, "tools/call", {"name": "project_status", "arguments": {"project": "sample"}}).json()
        assert "Search the notes" in r["result"]["content"][0]["text"]
        r = rpc(c, "tools/call", {"name": "project_status", "arguments": {"project": "nope"}}).json()
        assert "Could not do that" in r["result"]["content"][0]["text"]


def test_mcp_wrong_secret_or_host_refused(desk):
    with TestClient(build_server(desk, SECRET, [HOST])) as c:
        bad = c.post("/voice/guess/mcp", headers={"host": HOST}, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert bad.status_code == 404
        assert rpc(c, "tools/list", host="evil.example").status_code in (400, 421)
