"""Ask a persona in a real browser (spec-002 R3, R4): the composer picker, one persona about the open document,
all of them about a picked section with the $1.00 cap, answer cards side by side. Fake agent, real server."""

import threading
import time

import pytest
import uvicorn

from product_desk.agent_session import AgentSession
from product_desk.app import create_app
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from tests.e2e.test_desk_e2e import TOKEN, open_desk, page, shot  # noqa: F401  (fixtures)
from tests.helpers.fake_sdk import FakeClient, init
from tests.test_personas import ANSWER, done, say

pytest.importorskip("playwright.sync_api")


@pytest.fixture
def pdesk(sample_project, prefs_path):
    """A desk whose persona turns play `pdesk["personas"]`, one script per persona turn."""
    scripts, persona_scripts = [], []
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    box = {}

    def factory(project):
        hub = box["app"].state.hubs[project.id]
        return AgentSession(project.root, project.name, hub.emit, watcher=hub.watcher, client_factory=FakeClient.factory(scripts))
    app = create_app(registry, TOKEN, watch_interval=0.2, session_factory=factory,
                     persona_client_factory=FakeClient.factory(persona_scripts))
    box["app"] = app.app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield {"url": f"http://127.0.0.1:{port}/?t={TOKEN}", "root": sample_project, "scripts": scripts, "personas": persona_scripts}
    server.should_exit = True
    thread.join(timeout=10)


def open_alpha(page, pdesk):
    open_desk(page, pdesk)
    page.locator("nav li.doc", has_text="Alpha feature").first.click()
    page.frame_locator("#frame").get_by_text("Alpha feature").first.wait_for(timeout=10000)


def test_picker_lists_personas_and_needs_a_document(pdesk, page):
    open_desk(page, pdesk)
    page.wait_for_selector("#personabar:not([hidden])")
    options = page.locator("#personapick option").all_inner_texts()
    assert options == ["CEO", "End user", "Product designer", "Architect", "Tester (QA)", "UI expert", "Data engineer", "All 7 (cap $1.00)"]
    page.click("#personago")                                           # no document open yet
    assert "Open a document first" in page.locator("#askmsg").inner_text()
    assert page.locator(".prun").count() == 0
    assert page.errors == []


def test_ask_one_persona_about_the_document(pdesk, page):
    FakeClient.instances.clear()
    pdesk["personas"].append([init(), say(ANSWER), done(0.07)])
    open_alpha(page, pdesk)
    page.select_option("#personapick", "architect")
    page.fill("#prompt", "is this testable?")
    page.click("#personago")
    card = page.locator(".pcard[data-role=architect]")
    card.locator(".verdict").wait_for(timeout=5000)
    assert card.locator(".verdict").inner_text() == "Concerns"
    text = card.inner_text()
    assert "the plan is sound but the cap has no test." in text
    assert "No test for the cap" in text and "Fix: add test_ask_all_stops_at_cap." in text
    assert "Is $1.00 enough?" in text and "$0.07 (estimate)" in text
    page.locator(".prun .pfoot").wait_for(timeout=5000)
    assert "Spent ~$0.07 of the $1.00 cap" in page.locator(".prun .pfoot").inner_text()
    assert page.locator(".prun .pstop").count() == 0
    prompt = FakeClient.instances[-1].prompts[0]
    assert "About the whole document specs/001-alpha/spec.md" in prompt and "is this testable?" in prompt
    assert FakeClient.instances[-1].options.extra_args == {"agent": "architect"}
    assert page.input_value("#prompt") == ""
    shot(page, "personas-1-one")
    assert page.errors == []


def test_ask_all_about_a_section_stops_at_cap(pdesk, page):
    FakeClient.instances.clear()
    for verdict, cost in (("Like", 0.4), ("Block", 0.4), ("Concerns", 0.25)):
        pdesk["personas"].append([init(), say(ANSWER.replace("Concerns**", verdict + "**", 1)), done(cost)])
    open_alpha(page, pdesk)
    page.click("#asktoggle")
    page.wait_for_timeout(150)
    page.frame_locator("#frame").locator("h1", has_text="Alpha feature").click()
    page.wait_for_function("document.getElementById('aboutwhat').textContent.length > 0", timeout=3000)
    page.select_option("#personapick", "*")
    page.click("#personago")
    page.locator(".prun .pfoot").wait_for(timeout=8000)
    cards = page.locator(".prun .pcard")
    assert cards.count() == 7
    assert page.locator(".pcard .verdict").all_inner_texts() == ["Like", "Block", "Concerns"]
    for role in ("architect", "qa", "ui-expert", "data-engineer"):
        assert page.locator(f".pcard[data-role={role}] .pstate").inner_text() == "not asked: $1.00 cap reached"
    assert "Spent ~$1.05 of the $1.00 cap" in page.locator(".prun .pfoot").inner_text()
    first = FakeClient.instances[0].prompts[0]
    assert 'About a heading in specs/001-alpha/spec.md, section "spec-001 — Alpha feature"' in first
    # side by side: the first two cards share a row
    a, b = cards.nth(0).bounding_box(), cards.nth(1).bounding_box()
    assert abs(a["y"] - b["y"]) < 2 and b["x"] > a["x"]
    shot(page, "personas-2-all")
    assert page.errors == []
