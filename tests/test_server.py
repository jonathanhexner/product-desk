"""Against a real uvicorn server: the test client skips the WebSocket upgrade, so it can't catch a missing ws library."""

import asyncio
import json
import threading
import time

import pytest
import uvicorn
import websockets

from product_desk.app import create_app
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry

TOKEN = "server-token"


@pytest.fixture
def server(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    pid = registry.add(sample_project).id
    config = uvicorn.Config(create_app(registry, TOKEN, watch_interval=0.1), host="127.0.0.1", port=0, log_level="warning")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not srv.started:
        assert time.monotonic() < deadline, "server did not start"
        time.sleep(0.05)
    port = srv.servers[0].sockets[0].getsockname()[1]
    yield f"ws://127.0.0.1:{port}/ws/{pid}", sample_project
    srv.should_exit = True
    thread.join(timeout=10)


def test_real_server_pushes_file_change(server):
    url, project = server

    async def scenario():
        async with websockets.connect(f"{url}?t={TOKEN}") as ws:
            assert json.loads(await ws.recv())["type"] == "hello"
            (project / "TODO.md").write_text("- [ ] pushed\n", encoding="utf-8")
            return json.loads(await asyncio.wait_for(ws.recv(), 3))

    msg = asyncio.run(scenario())
    assert msg["changes"][0]["path"] == "TODO.md"


def test_real_server_refuses_socket_without_token(server):
    url, _ = server

    async def scenario():
        async with websockets.connect(url) as ws:
            await ws.recv()

    with pytest.raises(websockets.exceptions.ConnectionClosed) as err:
        asyncio.run(scenario())
    assert err.value.rcvd.code == 4403                  # the page can tell the owner why


def test_real_server_refuses_foreign_origin_socket_before_accept(server):
    url, _ = server

    async def scenario():
        async with websockets.connect(f"{url}?t={TOKEN}", origin="https://evil.example") as ws:
            await ws.recv()

    with pytest.raises(websockets.exceptions.InvalidStatus, match="403"):
        asyncio.run(scenario())
