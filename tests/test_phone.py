"""spec-005 phone access: tailscale serve in front of the 127.0.0.1 desk, owner's devices only."""

import json
import subprocess

import pytest
from starlette.testclient import TestClient

from product_desk.app import create_app
from product_desk.phone import PhoneError, read_tailnet, serve, stable_token
from product_desk.prefs import PhoneAccess, Prefs
from product_desk.projects import ProjectRegistry

TOKEN = "test-token"
TS_HOST = "pc.tailnet.ts.net"
OWNER = "owner@example.com"
STATUS = {"BackendState": "Running", "Self": {"DNSName": "PC.tailnet.ts.net.", "UserID": 7},
          "User": {"7": {"LoginName": "Owner@example.com"}}}


@pytest.fixture
def registry(sample_project, prefs_path):
    prefs = Prefs.load(prefs_path)
    prefs.phone = PhoneAccess(hosts=[TS_HOST], logins=[OWNER])
    registry = ProjectRegistry(prefs)
    registry.select(registry.add(sample_project).id)
    return registry


def phone_client(registry, client="127.0.0.1"):
    # tailscale serve keeps the tailnet name as Host; on Windows it connects from the device's tailnet address.
    return TestClient(create_app(registry, TOKEN), base_url=f"https://{TS_HOST}", client=(client, 0))


def test_owner_device_through_serve_is_allowed(registry):
    r = phone_client(registry).get("/api/projects", headers={"tailscale-user-login": OWNER,
                                                             "origin": f"https://{TS_HOST}"})
    assert r.status_code == 200


def test_no_tailscale_user_is_refused(registry):
    # Funnel (public) requests carry no Tailscale user.
    r = phone_client(registry).get("/api/projects")
    assert r.status_code == 403 and r.text == "not your device"


def test_other_tailscale_user_is_refused(registry):
    r = phone_client(registry).get("/api/projects", headers={"tailscale-user-login": "guest@example.com"})
    assert r.status_code == 403 and r.text == "not your device"


def test_foreign_origin_on_tailnet_host_is_refused(registry):
    r = phone_client(registry).get("/api/projects", headers={"tailscale-user-login": OWNER,
                                                             "origin": "https://evil.example"})
    assert r.status_code == 403 and r.text == "foreign origin"


def test_phone_socket_needs_token(registry):
    pid = registry.selected.id
    c = phone_client(registry)
    hdr = {"tailscale-user-login": OWNER, "origin": f"https://{TS_HOST}"}
    with c.websocket_connect(f"wss://{TS_HOST}/ws/{pid}?t={TOKEN}", headers=hdr) as ws:
        assert ws.receive_json()["type"] == "hello"


def test_tailnet_host_refused_when_phone_off(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    r = phone_client(registry).get("/api/projects", headers={"tailscale-user-login": OWNER})
    assert r.status_code == 403 and r.text == "wrong host"


def test_read_tailnet_parses_status():
    t = read_tailnet(json.dumps(STATUS))
    assert (t.host, t.login) == (TS_HOST, OWNER)


def test_read_tailnet_signed_out_is_plain():
    with pytest.raises(PhoneError, match="not signed in"):
        read_tailnet(json.dumps({"BackendState": "NeedsLogin", "Self": {}}))


def test_stable_token_survives_restart(tmp_path):
    path = tmp_path / "secrets.json"
    first = stable_token(path)
    assert stable_token(path) == first and json.loads(path.read_text())["desk_token"] == first


def test_serve_runs_tailscale_serve():
    calls = []

    def run(cmd):
        calls.append(cmd[1:])
        out = json.dumps(STATUS) if cmd[1] == "status" else ""
        return subprocess.CompletedProcess(cmd, 0, out, "")

    assert serve(8765, run=run, exe="tailscale").host == TS_HOST
    assert calls == [["status", "--json"], ["serve", "--bg", "8765"]]


def test_serve_not_enabled_is_plain():
    def run(cmd):
        if cmd[1] == "status":
            return subprocess.CompletedProcess(cmd, 0, json.dumps(STATUS), "")
        raise subprocess.TimeoutExpired(cmd, 20, output="To enable, visit: https://login.tailscale.com/f/serve?x")

    with pytest.raises(PhoneError, match="not enabled.*login.tailscale.com"):
        serve(8765, run=run, exe="tailscale")


def test_tailnet_address_with_owner_login_is_allowed(registry):
    r = phone_client(registry, "100.120.133.9").get("/api/projects", headers={"tailscale-user-login": OWNER})
    assert r.status_code == 200


def test_tailnet_address_with_local_host_is_refused(registry):
    c = TestClient(create_app(registry, TOKEN), base_url="http://127.0.0.1:8765", client=("100.120.133.9", 0))
    assert c.get("/api/projects", headers={"tailscale-user-login": OWNER}).text == "wrong host"


def test_tailnet_address_refused_when_phone_off(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    r = phone_client(registry, "100.120.133.9").get("/api/projects", headers={"tailscale-user-login": OWNER})
    assert r.text == "local only"


def test_lan_address_still_refused(registry):
    r = phone_client(registry, "192.168.1.20").get("/api/projects", headers={"tailscale-user-login": OWNER})
    assert r.text == "local only"
