"""Layouts and roles (W6, R14): role anchors in briefs, and the prefs / roles routes."""

import pytest
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.layout import inject_role_anchor, is_brief, role_anchor
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry

TOKEN = "test-token"
BASE = "http://127.0.0.1:8765"
ROLES = {"ceo": "top", "eng": "eng", "arch": "#arch", "bad": "x\"><script>"}
BRIEF = "<!doctype html><html><head><title>b</title></head><body><section id=arch>A</section></body></html>"


def test_is_brief():
    assert is_brief("specs/001-x/brief.html") and is_brief(r"specs\001-x\Brief.HTML")
    assert not is_brief("specs/001-x/spec.html") and not is_brief("brief.html.md")


def test_role_anchor():
    assert role_anchor(ROLES, "eng") == "eng"
    assert role_anchor(ROLES, "arch") == "arch"                       # a leading # is allowed in desk.yaml
    assert role_anchor(ROLES, None) is None and role_anchor(ROLES, "prod") is None
    assert role_anchor(ROLES, "bad") is None                          # never written into the page


def test_inject_runs_before_the_page_scripts():
    out = inject_role_anchor(BRIEF, "arch")
    assert out.startswith("<!doctype html><html><head><script>if(!location.hash){location.hash=\"arch\";}</script><title>")
    assert inject_role_anchor("<!DOCTYPE html><p>x", "eng").startswith("<!DOCTYPE html><script>")   # no quirks mode
    assert inject_role_anchor("<p>x", "eng").startswith("<script>")


@pytest.fixture
def setup(sample_project, prefs_path):
    (sample_project / "specs" / "001-alpha" / "brief.html").write_text(BRIEF, encoding="utf-8")
    (sample_project / "specs" / "001-alpha" / "spec.html").write_text(BRIEF, encoding="utf-8")
    registry = ProjectRegistry(Prefs.load(prefs_path))
    pid = registry.add(sample_project).id
    registry.select(pid)
    return TestClient(create_app(registry, TOKEN), base_url=BASE, client=("127.0.0.1", 50000)), registry, pid, prefs_path


def test_prefs_routes_roundtrip(setup):
    client, registry, pid, prefs_path = setup
    assert client.get("/api/prefs").json() == {"layout": {}, "role": None, "pinned": {}}
    r = client.put("/api/prefs", json={"layout": {"chat": False, "nav_width": 300}, "role": "arch",
                                       "pinned": {pid: ["specs/001-alpha/brief.html"]}})
    assert r.status_code == 200
    again = Prefs.load(prefs_path)                                   # saved to disk
    assert again.layout == {"chat": False, "nav_width": 300} and again.role == "arch"
    assert again.pinned == {pid: ["specs/001-alpha/brief.html"]}
    assert client.get("/api/prefs").json()["role"] == "arch"


def test_put_prefs_cannot_change_other_prefs(setup):
    client, registry, pid, _ = setup
    r = client.put("/api/prefs", json={"permission_mode": "bypassPermissions"})
    assert r.status_code == 422 and registry.prefs.permission_mode == "default"
    assert client.put("/api/prefs", json={"pinned": {"no-such-project": ["a.md"]}}).status_code == 404


def test_put_prefs_refused_from_foreign_origin(setup):
    client, _, _, _ = setup
    r = client.put("/api/prefs", json={"role": "eng"}, headers={"origin": "https://evil.example"})
    assert r.status_code == 403


def test_roles_route_reads_desk_yaml(setup):
    client, _, pid, _ = setup
    assert client.get(f"/api/projects/{pid}/roles").json()["roles"]["arch"] == "arch"     # the default roles
    assert client.get("/api/projects/nope/roles").status_code == 404


def test_brief_served_with_role_anchor_only_for_briefs(setup):
    client, _, pid, _ = setup
    plain = client.get(f"/doc/{pid}/specs/001-alpha/brief.html").text
    assert "location.hash" not in plain                              # no role picked yet
    client.put("/api/prefs", json={"role": "arch"})
    brief = client.get(f"/doc/{pid}/specs/001-alpha/brief.html").text
    assert 'location.hash="arch"' in brief and "deskAsk" in brief    # the Ask picker is still there
    assert "location.hash" not in client.get(f"/doc/{pid}/specs/001-alpha/spec.html").text
