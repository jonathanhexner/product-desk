"""spec-005 feature pages: status files kept by Claude, answers kept by the desk."""

import json

import pytest
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from product_desk.status import StatusError, StatusStore

TOKEN = "test-token"


@pytest.fixture
def registry(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    return registry


@pytest.fixture
def client(registry):
    return TestClient(create_app(registry, TOKEN), base_url="http://127.0.0.1:8765", client=("127.0.0.1", 50000))


def test_list_shows_feature_with_waiting_count_and_lifecycle(client, registry):
    body = client.get("/api/status", params={"project": registry.selected.id}).json()
    assert [f["id"] for f in body["features"]] == ["002-search"]
    f = body["features"][0]
    assert f["title"] == "Search the notes" and f["waiting"] == 2 and f["step"] == 4
    assert len(body["lifecycle"]) == 9 and body["lifecycle"][0] == "PRD written"


def test_page_returns_status_answers_and_lifecycle(client, registry):
    body = client.get("/api/status/002-search", params={"project": registry.selected.id}).json()
    assert body["status"]["decisions"][0]["options"][0]["recommended"] is True
    assert body["answers"] == {} and body["status"]["next"][1]["who"] == "you"


def test_answer_saved_to_answers_file_not_status_file(client, registry, sample_project):
    pid = registry.selected.id
    before = (sample_project / ".desk/status/002-search.json").read_text(encoding="utf-8")
    r = client.post("/api/status/002-search/answer", json={"project": pid, "decision": "d1", "choice": "live", "note": "ok"})
    assert r.status_code == 200 and r.json()["d1"]["choice"] == "live"
    saved = json.loads((sample_project / ".desk/status/002-search.answers.json").read_text(encoding="utf-8"))
    assert saved["d1"]["note"] == "ok" and saved["d1"]["at"]
    assert (sample_project / ".desk/status/002-search.json").read_text(encoding="utf-8") == before
    listing = client.get("/api/status", params={"project": pid}).json()
    assert listing["features"][0]["waiting"] == 1


def test_free_text_answer_when_other_allowed(client, registry):
    r = client.post("/api/status/002-search/answer",
                    json={"project": registry.selected.id, "decision": "d1", "choice": "only on the PC"})
    assert r.status_code == 200 and r.json()["d1"]["choice"] == "only on the PC"


def test_free_text_refused_when_other_not_allowed(client, registry):
    r = client.post("/api/status/002-search/answer",
                    json={"project": registry.selected.id, "decision": "d2", "choice": "maybe"})
    assert r.status_code == 400 and "not one of the options" in r.json()["detail"]


def test_unknown_decision_and_bad_id_refused(client, registry):
    pid = registry.selected.id
    assert client.post("/api/status/002-search/answer", json={"project": pid, "decision": "zz", "choice": "x"}).status_code == 400
    assert client.get("/api/status/..%2Fdesk", params={"project": pid}).status_code in (400, 404)


def test_broken_status_file_is_listed_with_plain_error(client, registry, sample_project):
    (sample_project / ".desk/status/003-bad.json").write_text("{not json", encoding="utf-8")
    body = client.get("/api/status", params={"project": registry.selected.id}).json()
    bad = [f for f in body["features"] if f["id"] == "003-bad"][0]
    assert "not valid JSON" in bad["error"]


def test_no_status_dir_means_no_features(tmp_path):
    assert StatusStore(tmp_path, ".desk/status").ids() == []


def test_status_dir_outside_project_refused(tmp_path):
    with pytest.raises(StatusError, match="outside the project"):
        StatusStore(tmp_path / "p", "../elsewhere")


def test_lifecycle_from_desk_yaml(client, registry, sample_project):
    cfg = sample_project / ".desk/desk.yaml"
    cfg.write_text(cfg.read_text(encoding="utf-8") + "lifecycle: [Idea, Built, Shipped]\n", encoding="utf-8")
    body = client.get("/api/status", params={"project": registry.selected.id}).json()
    assert body["lifecycle"] == ["Idea", "Built", "Shipped"]


def test_agent_is_told_the_desk_conventions(sample_project):
    from product_desk.agent_context import desk_context
    from product_desk.agent_session import AgentSession
    from product_desk.config import DeskConfig
    text = desk_context(sample_project, DeskConfig.load(sample_project))
    assert ".desk/status/<id>.json" in text and ".answers.json" in text and "0: PRD written" in text
    assert "no views yet" in text                                   # the sample project has no arch/
    opts = AgentSession(sample_project, "S", lambda e: None, append_prompt=text).options()
    assert opts.system_prompt == {"type": "preset", "preset": "claude_code", "append": text}
