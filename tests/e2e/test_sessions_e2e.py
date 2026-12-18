"""The session list in a real browser (spec-001 R12): pick a saved session, see where it left off, continue it."""

from types import SimpleNamespace

import pytest

from product_desk import transcripts
from product_desk.projects import project_id
from product_desk.transcripts import TranscriptStore
from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (fixtures)
from tests.helpers.fake_sdk import FakeClient, delta, init, result

pytest.importorskip("playwright.sync_api")


def test_continue_a_saved_session(desk, page, prefs_path, monkeypatch):
    pid = project_id(desk["root"].resolve())
    TranscriptStore(prefs_path.parent / "sessions").add(pid, "s-old", "plan the release")
    monkeypatch.setattr(transcripts, "sdk_messages", lambda sid, root: [
        SimpleNamespace(type="user", message={"content": "plan the release"}),
        SimpleNamespace(type="assistant", message={"content": [{"type": "text", "text": "Three steps: tag, build, ship."}]})])
    desk["scripts"].append([init(session_id="s-old"), delta("Tagging now."), result(session_id="s-old")])
    FakeClient.instances.clear()
    open_desk(page, desk)
    page.wait_for_function("document.querySelectorAll('#sessions option').length === 2")
    assert page.locator("#sessions").input_value() == ""                 # a fresh desk starts a new conversation
    assert "plan the release" in page.locator("#sessions option").nth(1).inner_text()
    page.select_option("#sessions", "s-old")
    page.wait_for_selector("#log .summary")
    assert page.locator("#log .you").inner_text() == "plan the release"
    assert page.locator("#log .claude").inner_text() == "Three steps: tag, build, ship."
    assert "Continuing: plan the release" in page.locator("#log .summary").inner_text()
    shot(page, "sessions-1-opened")
    page.fill("#prompt", "do step 1")
    page.press("#prompt", "Control+Enter")
    page.wait_for_function("document.querySelectorAll('#log .summary').length === 2 && document.getElementById('state').textContent === 'ready'"
                           " && document.getElementById('log').textContent.includes('Tagging now.')")
    assert FakeClient.instances[-1].options.resume == "s-old"
    assert page.locator("#sessions").input_value() == "s-old"
    page.select_option("#sessions", "")
    page.wait_for_function("document.getElementById('log').textContent === 'New conversation.'")
    shot(page, "sessions-2-new")
    assert page.errors == []
