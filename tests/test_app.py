import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from product_desk.app import create_app
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry

TOKEN = "test-token"
BASE = "http://127.0.0.1:8765"


@pytest.fixture
def registry(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    return registry


def client(registry, host=("127.0.0.1", 50000), **kw):
    return TestClient(create_app(registry, TOKEN), base_url=BASE, client=host, **kw)


def test_local_client_gets_page(registry):
    r = client(registry).get("/")
    assert r.status_code == 200 and "product-desk" in r.text


def test_rejects_non_local_client(registry):
    r = client(registry, host=("192.168.1.20", 50000)).get("/api/projects")
    assert r.status_code == 403 and r.text == "local only"


def test_wrong_host_rejected(registry):
    r = client(registry).get("/api/projects", headers={"host": "evil.example:8765"})
    assert r.status_code == 403 and r.text == "wrong host"


def test_foreign_origin_rejected(registry):
    r = client(registry).post("/api/projects", json={"path": "C:/"}, headers={"origin": "https://evil.example"})
    assert r.status_code == 403 and r.text == "foreign origin"


def test_other_local_port_origin_rejected(registry):
    r = client(registry).get("/api/projects", headers={"origin": "http://localhost:3000"})
    assert r.status_code == 403


def test_same_origin_allowed(registry):
    r = client(registry).get("/api/projects", headers={"origin": BASE})
    assert r.status_code == 200


def test_ws_without_token_rejected(registry, caplog):
    pid = registry.selected.id
    with pytest.raises(WebSocketDisconnect) as err:
        with client(registry).websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}") as ws:
            ws.receive_json()                            # closed at once, nothing sent
    assert err.value.code == 4403
    assert "missing token" in caplog.text


def test_ws_with_token_accepted(registry):
    pid = registry.selected.id
    with client(registry).websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}") as ws:
        assert ws.receive_json() == {"type": "hello", "project": pid, "state": "idle"}


def test_ws_foreign_origin_rejected(registry):
    pid = registry.selected.id
    with pytest.raises(WebSocketDisconnect):
        with client(registry).websocket_connect(f"ws://127.0.0.1:8765/ws/{pid}?t={TOKEN}", headers={"origin": "https://evil.example"}):
            pass


def test_nav_route_returns_sections(registry):
    pid = registry.selected.id
    r = client(registry).get("/api/nav", params={"project": pid})
    assert r.status_code == 200
    assert [s["title"] for s in r.json()["sections"]] == ["Roadmap", "Issues", "TODO", "Specs"]


def test_add_missing_project_is_plain(registry, tmp_path):
    r = client(registry).post("/api/projects", json={"path": str(tmp_path / "nope")})
    assert r.status_code == 400 and "project folder not found" in r.json()["detail"]


def test_bad_desk_yaml_is_plain(registry):
    project = registry.selected
    (project.root / ".desk" / "desk.yaml").write_text("navigater: []\n", encoding="utf-8")
    r = client(registry).get("/api/nav", params={"project": project.id})
    assert r.status_code == 422 and "'navigater'" in r.json()["detail"]


def test_missing_project_message(registry):
    r = client(registry).get("/api/nav", params={"project": "nope-000000"})
    assert r.status_code == 404 and "unknown project" in r.json()["detail"]


def test_doc_route_returns_markdown(registry):
    r = client(registry).get("/api/doc", params={"project": registry.selected.id, "path": "TODO.md"})
    assert r.status_code == 200 and r.json()["kind"] == "markdown"


def test_render_ok_flow(registry):
    import sys
    from pathlib import Path
    project = registry.selected
    fake = Path(__file__).parent / "helpers" / "fake_render.py"
    yaml_path = project.root / ".desk" / "desk.yaml"
    yaml_path.write_text(yaml_path.read_text(encoding="utf-8") + f"render: '\"{sys.executable}\" \"{fake}\"'\n", encoding="utf-8")
    c = client(registry)
    params = {"project": project.id, "path": "TODO.md"}
    first = c.get("/api/doc", params=params)
    assert first.status_code == 409 and str(fake) in first.json()["command"]
    assert c.post(f"/api/projects/{project.id}/render-ok").status_code == 200
    second = c.get("/api/doc", params=params)
    assert second.status_code == 200 and second.json()["shown"] == "TODO.html" and second.json()["rendered"]
    assert any(k.endswith(f"\"{fake}\"") for k in registry.prefs.render_ok)


def test_raw_document_is_sandboxed(registry):
    (registry.selected.root / "page.html").write_text("<script>parent.location</script>", encoding="utf-8")
    r = client(registry).get(f"/doc/{registry.selected.id}/page.html")
    assert r.status_code == 200 and r.headers["content-security-policy"].startswith("sandbox allow-scripts")
    assert "allow-same-origin" not in r.headers["content-security-policy"]


def test_raw_document_outside_project_refused(registry):
    r = client(registry).get(f"/doc/{registry.selected.id}/..%2F..%2Fsecret.md")
    assert r.status_code == 404


def test_ws_pushes_file_changes(registry):
    import os
    import time
    project = registry.selected
    c = TestClient(create_app(registry, TOKEN, watch_interval=0.1), base_url=BASE, client=("127.0.0.1", 50000))
    with c.websocket_connect(f"ws://127.0.0.1:8765/ws/{project.id}?t={TOKEN}") as ws:
        assert ws.receive_json()["type"] == "hello"
        todo = project.root / "TODO.md"
        todo.write_text("- [ ] new item\n", encoding="utf-8")
        later = time.time() + 5
        os.utime(todo, (later, later))
        msg = ws.receive_json()
    assert msg["type"] == "files"
    assert msg["changes"] == [{"path": "TODO.md", "kind": "modified", "origin": "outside"}]


def test_page_script_is_served(registry):
    c = client(registry)
    assert 'src="/static/desk.js"' in c.get("/").text
    r = c.get("/static/desk.js")
    assert r.status_code == 200 and "chatEvent" in r.text
