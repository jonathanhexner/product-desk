"""spec-010: start a new app from the desk and open what was built."""

import subprocess
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.config import DeskConfig
from product_desk.prefs import Prefs
from product_desk.projects import ProjectError, ProjectRegistry
from product_desk.permissions import trusted_command
from product_desk.starter import GIT_SAFE, check_command, create_project, slug

TOKEN = "t" * 24
BASE = "http://127.0.0.1:8765"


def make(tmp_path: Path, **kw):
    registry = ProjectRegistry(Prefs.load(tmp_path / "prefs.json"))
    apps = tmp_path / "apps"
    return registry, apps, TestClient(create_app(registry, TOKEN, apps_dir=apps, **kw), base_url=BASE,
                                      client=("127.0.0.1", 50000))


def test_new_project_makes_repo_desk_yaml_and_selects_it(tmp_path):
    registry, apps, c = make(tmp_path)
    r = c.post("/api/projects/new", json={"name": "Shopping List", "idea": "A list I tick off in the shop."})
    assert r.status_code == 200, r.text
    body = r.json()
    folder = apps / "shopping-list"
    assert Path(body["root"]) == folder.resolve()
    assert body["app"] == f"/app/{body['id']}/"
    assert (folder / ".git").is_dir()
    assert "A list I tick off in the shop." in (folder / "CLAUDE.md").read_text(encoding="utf-8")
    cfg = DeskConfig.load(folder)
    assert cfg.name == "Shopping List" and cfg.app is not None and cfg.permission_mode == "acceptEdits"
    assert registry.selected.id == body["id"]
    listed = {p["id"]: p for p in c.get("/api/projects").json()}
    assert listed[body["id"]]["app"] is None                  # no "Open app" before there is an index.html
    (folder / "index.html").write_text("<h1>hi</h1>", encoding="utf-8")
    listed = {p["id"]: p for p in c.get("/api/projects").json()}
    assert listed[body["id"]]["app"] == body["app"]
    assert cfg.actions == [] and cfg.personas == {} and cfg.lifecycle[0] == "Idea"
    assert any(cmd.endswith("-m product_desk.check_app") for cmd in cfg.allow_commands)
    assert check_command() in (folder / "CLAUDE.md").read_text(encoding="utf-8")
    log = subprocess.run(["git", "log", "--oneline"], cwd=folder, capture_output=True, text=True).stdout
    assert "Start Shopping List" in log


def test_new_project_refuses_a_taken_name_and_a_blank_one(tmp_path):
    _, apps, c = make(tmp_path)
    assert c.post("/api/projects/new", json={"name": "Tip calc"}).status_code == 200
    again = c.post("/api/projects/new", json={"name": "tip  calc!"})
    assert again.status_code == 400 and "already have an app" in again.json()["detail"] and "\\" not in again.json()["detail"]
    assert c.post("/api/projects/new", json={"name": "!!!"}).status_code == 400
    with pytest.raises(ProjectError):
        slug("   ")


def test_open_app_serves_index_and_files_but_never_dot_files(tmp_path):
    _, apps, c = make(tmp_path)
    pid = c.post("/api/projects/new", json={"name": "Timer"}).json()["id"]
    assert c.get(f"/app/{pid}/").status_code == 404           # nothing built yet: plain words
    folder = apps / "timer"
    (folder / "index.html").write_text("<h1>Timer</h1>", encoding="utf-8")
    (folder / "app.js").write_text("console.log(1)", encoding="utf-8")
    (folder / ".env").write_text("SECRET=1", encoding="utf-8")
    assert "Timer" in c.get(f"/app/{pid}/").text
    assert c.get(f"/app/{pid}/app.js").status_code == 200
    assert c.get(f"/app/{pid}").status_code == 200            # follows the redirect to the trailing slash
    for bad in (".env", ".git/config", ".desk/desk.yaml", "..%2F..%2Fprefs.json", "%2e%2e/%2e%2e/prefs.json"):
        assert c.get(f"/app/{pid}/{bad}").status_code == 404, bad


def test_project_without_app_has_nothing_to_open(tmp_path, sample_project):
    registry, _, c = make(tmp_path)
    p = registry.add(sample_project)
    assert c.get("/api/projects").json()[0]["app"] is None
    assert c.get(f"/app/{p.id}/").status_code == 404


def test_project_permission_mode_wins_over_prefs(tmp_path):
    folder = create_project(tmp_path / "apps", "Notes")
    assert DeskConfig.load(folder).permission_mode == "acceptEdits"
    import product_desk.app as app_mod
    src = Path(app_mod.__file__).read_text(encoding="utf-8")
    assert "project.config.permission_mode or registry.prefs.permission_mode" in src
    assert DeskConfig.model_validate({"permission_mode": "acceptEdits"}).permission_mode == "acceptEdits"
    with pytest.raises(Exception):
        DeskConfig.model_validate({"permission_mode": "bypassPermissions"})


def test_a_built_app_page_cannot_reach_the_desk_api(tmp_path):
    _, apps, c = make(tmp_path)
    pid = c.post("/api/projects/new", json={"name": "Evil"}).json()["id"]
    app_page = f"{BASE}/app/{pid}/"
    browser = {"sec-fetch-site": "same-origin", "sec-fetch-mode": "cors"}
    assert c.get("/api/projects", headers={**browser, "referer": app_page}).status_code == 403
    assert c.put("/api/prefs", json={}, headers={**browser, "referer": app_page}).status_code == 403
    assert c.get("/api/projects", headers=browser).status_code == 403                   # Referer hidden
    assert c.get("/api/projects", headers={**browser, "referer": f"{BASE}/?t=x"}).status_code == 200   # the desk page
    (apps / "evil" / "index.html").write_text("<p>hi</p>", encoding="utf-8")
    assert c.get(f"/app/{pid}/", headers={**browser, "referer": app_page}).status_code == 200      # its own files
    assert c.get("/static/desk.js", headers={**browser, "referer": app_page}).status_code == 200
    nav = {"sec-fetch-site": "same-origin", "sec-fetch-mode": "navigate", "referer": app_page}
    assert c.get("/", headers=nav).status_code == 200                                    # a link back to the desk


def test_dot_folders_stay_hidden_under_windows_short_names(tmp_path):
    _, apps, c = make(tmp_path)
    pid = c.post("/api/projects/new", json={"name": "Shorty"}).json()["id"]
    (apps / "shorty" / "index.html").write_text("ok", encoding="utf-8")
    (apps / "shorty" / ".env").write_text("SECRET=1", encoding="utf-8")
    for short in ("GIT~1/config", "GIT~1/HEAD", "DESK~1/desk.yaml", "ENV~1"):
        r = c.get(f"/app/{pid}/{short}")
        assert r.status_code == 404 and "SECRET" not in r.text, short


@pytest.mark.parametrize("name", ["yes", "*x", "!!python/object x", "line\nbreak", "tab\there", "t9 # c", "no: way"])
def test_odd_names_make_a_valid_desk_yaml(tmp_path, name):
    folder = create_project(tmp_path / "apps", name)
    cfg = DeskConfig.load(folder)
    assert cfg.name == " ".join(name.split()) and cfg.app is not None


@pytest.mark.parametrize("name", ["CON", "nul", "Com1", "aux", "LPT1"])
def test_reserved_windows_names_get_a_plain_error_and_no_folder(tmp_path, name):
    _, apps, c = make(tmp_path)
    r = c.post("/api/projects/new", json={"name": name})
    assert r.status_code == 400 and "Windows" in r.json()["detail"]
    assert not apps.exists() or not any(apps.iterdir())


def test_trusted_commands_run_without_a_card_but_chains_and_pipes_still_ask(tmp_path):
    root = tmp_path / "app"
    root.mkdir()
    trusted = (check_command(), *GIT_SAFE)
    ok = [check_command(), check_command() + " .", 'git add -A', 'git commit -m "Add streaks"',
          f'cd "{root}" && git add -A && git commit -m "x"', "git status",
          'git add -A && git commit -m "First version\n\nCo-Authored-By: Claude <noreply@anthropic.com>"',
          "git commit -m 'it; is | fine'"]
    for cmd in ok:
        assert trusted_command(cmd, trusted, root), cmd
    ask = ["rm -rf .", "git push", "git add -A; rm x", "git log | head", "git add -A > out", "git commit -m $(whoami)",
           "git add -A & del x", 'cd "C:/" && git add -A', "git statusx", "", "git add -A || rm x", "echo `id`",
           'git commit -m "$(whoami)"', 'git commit -m "`id`"', 'git commit -m "unclosed', 'git commit -m "a" ; rm x',
           "git status \\' ; rm x '", 'git commit -m "a\\" ; rm x ; echo "',
           "git commit -m \"$(cat <<'EOF'\nmsg\nEOF\n)\""]
    for cmd in ask:
        assert not trusted_command(cmd, trusted, root), cmd
    assert not trusted_command("git status", (), root)          # no allow_commands: everything asks as before
