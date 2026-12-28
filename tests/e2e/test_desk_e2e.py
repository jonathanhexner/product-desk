"""The page in a real browser (Chromium via Playwright) against a real server and a fake agent (R4-R10)."""

import os
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from product_desk.agent_session import AgentSession
from product_desk.app import create_app
from product_desk.prefs import Prefs
from product_desk.projects import ProjectRegistry
from tests.helpers.fake_sdk import FakeClient, ask_tool, delta, init, result, wait_interrupt

sync_api = pytest.importorskip("playwright.sync_api")
TOKEN = "e2e-token"
SHOTS = Path(os.environ.get("DESK_E2E_SHOTS", "")) if os.environ.get("DESK_E2E_SHOTS") else None
FAKE_RENDER = Path(__file__).parent.parent / "helpers" / "fake_render.py"


@pytest.fixture
def desk(sample_project, prefs_path):
    """Start a server; `desk["scripts"]` is what the fake agent plays, one list per prompt."""
    scripts = []
    registry = ProjectRegistry(Prefs.load(prefs_path))
    registry.select(registry.add(sample_project).id)
    box = {}

    def factory(project):
        hub = box["app"].state.hubs[project.id]
        return AgentSession(project.root, project.name, hub.emit, watcher=hub.watcher,
                            client_factory=FakeClient.factory(scripts))
    app = create_app(registry, TOKEN, watch_interval=0.2, session_factory=factory)
    box["app"] = app.app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield {"url": f"http://127.0.0.1:{port}/?t={TOKEN}", "root": sample_project, "scripts": scripts}
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def page():
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:                       # browsers not installed: `python -m playwright install chromium`
            pytest.skip(f"no Chromium for Playwright: {exc}")
        pg = browser.new_page(viewport={"width": 1400, "height": 900})
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        yield pg
        browser.close()


def shot(pg, name):
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)


def open_desk(pg, desk):
    pg.goto(desk["url"])
    pg.wait_for_selector("nav li.doc", state="attached")      # hidden behind the Browse tab on a phone
    pg.wait_for_function("document.getElementById('state').textContent === 'ready'")


def test_navigator_and_document(desk, page):
    open_desk(page, desk)
    sections = page.locator("nav .box h2, nav > div h2").all_inner_texts() or page.locator("nav h2").all_inner_texts()
    assert [s.lower() for s in sections if not s.lower().startswith("needs you")] == ["roadmap", "issues", "todo", "specs"]
    assert page.locator("#needs h2").inner_text().lower().startswith("needs you")      # spec-009: on top of the navigator
    page.locator("nav li.doc", has_text="Alpha feature").first.click()
    page.wait_for_selector("#frame")
    frame = page.frame_locator("#frame")
    frame.locator("body").get_by_text("Alpha feature").first.wait_for(timeout=10000)
    assert page.locator("nav li[aria-current]").count() >= 1
    shot(page, "1-document")
    assert page.errors == []


def test_doc_refreshes_after_edit(desk, page):
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="tidy the README").click()
    page.frame_locator("#frame").get_by_text("tidy the README").first.wait_for(timeout=10000)
    start = time.monotonic()
    (desk["root"] / "TODO.md").write_text("# TODO\n\n- [ ] written outside the desk\n", encoding="utf-8")
    page.wait_for_selector(".flag", timeout=3000)
    page.frame_locator("#frame").get_by_text("written outside the desk").first.wait_for(timeout=3000)
    assert time.monotonic() - start < 3
    assert "changed outside this session" in page.locator(".flag").inner_text()
    page.locator("nav li", has_text="written outside the desk").wait_for(timeout=3000)     # navigator refreshed too
    shot(page, "2-outside-edit")


def test_chat_stream_and_approval(desk, page):
    desk["scripts"].append([init(), delta("Let me tidy "), delta("the TODO."),
                            ask_tool("Edit", file_path=str(desk["root"] / "TODO.md"), new_string="x"), result(cost=0.02)])
    open_desk(page, desk)
    page.fill("#prompt", "tidy TODO")
    page.press("#prompt", "Control+Enter")
    page.wait_for_selector(".card")
    assert page.locator("#log .you").inner_text() == "tidy TODO"
    assert page.locator("#log .claude").first.inner_text() == "Let me tidy the TODO."
    card = page.locator(".card")
    assert "Claude wants to use Edit" in card.inner_text() and "TODO.md" in card.inner_text()
    assert page.locator("#state").inner_text() == "waiting for you"        # spec-010: an approval waits
    shot(page, "3-approval")
    card.get_by_role("button", name="Approve").click()
    page.wait_for_selector("#log .summary")
    assert page.locator(".card").count() == 0
    assert "decision=allow" in page.locator("#log").inner_text()
    assert "Done - on your subscription, no charge (~$0.02 at API prices)" in page.locator("#log .summary").inner_text()
    assert page.locator("#state").inner_text() == "ready"
    shot(page, "4-done")
    assert page.errors == []


REPLY_MD = ("## You can now\n"
            "- split the **bill** by *people*\n"
            "- add a `tip`\n"
            "  - nested item\n"
            "1. open [the app](https://example.com/app)\n"
            "2. tap it\n\n"
            "> a quote\n\n"
            "| Item | Price | Notes that are long enough to need room on a phone screen |\n"
            "|---|---:|---|\n"
            "| Pizza | 12.50 | shared between everyone at the table tonight, with extra cheese |\n\n"
            "```\nprint('hi')  # **not bold**\n```\n"
            "<img src=x onerror=\"window.pwned=1\"> and javascript:alert(1) and [bad](javascript:alert(1))")


def test_reply_markdown_is_formatted_and_safe(desk, page):
    """spec-011 R1-R5: formatted while streaming (marks split across chunks), HTML stays text, table scrolls inside."""
    pieces = [REPLY_MD[i:i + 7] for i in range(0, len(REPLY_MD), 7)]      # "**bi" + "ll**" etc.
    desk["scripts"].append([init(), *[delta(p) for p in pieces], result()])
    page.set_viewport_size({"width": 390, "height": 844})
    open_desk(page, desk)
    page.locator("#tabbar button[data-tab=chat]").click()
    page.fill("#prompt", "what can it do")
    page.click("#send")
    page.wait_for_selector("#log .summary")
    box = page.locator("#log .claude")
    assert box.locator(".md-h").inner_text() == "You can now"
    assert box.locator("ul > li strong").inner_text() == "bill"
    assert box.locator("ul > li em").inner_text() == "people"
    assert box.locator("ul > li > code").inner_text() == "tip"
    assert box.locator("ul ul li").inner_text() == "nested item"
    assert box.locator("ol > li").count() == 2
    link = box.locator("ol a")
    assert link.get_attribute("href") == "https://example.com/app" and link.get_attribute("target") == "_blank"
    assert box.locator("blockquote").inner_text() == "a quote"
    assert box.locator("table th").count() == 3 and box.locator("table td").first.inner_text() == "Pizza"
    assert "**not bold**" in box.locator("pre code").inner_text()
    text = box.inner_text()
    assert "**" not in text.replace("**not bold**", "") and "## " not in text
    assert '<img src=x onerror="window.pwned=1">' in text                     # R4: shown, never run
    assert box.locator("img").count() == 0 and page.evaluate("window.pwned") is None
    assert box.locator("a[href^=javascript]").count() == 0 and "[bad](javascript:alert(1))" in text
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")   # R2
    assert page.evaluate("document.querySelector('#log .md-table').getBoundingClientRect().right"
                         " <= window.innerWidth")                              # the table stays on screen
    shot(page, "11-reply-markdown")
    assert page.errors == []


def test_question_card(desk, page):
    q = {"question": "Which layout?", "header": "Layout", "multiSelect": False,
         "options": [{"label": "Tabs", "description": "one at a time"}, {"label": "Split", "description": ""}]}
    desk["scripts"].append([init(), ask_tool("AskUserQuestion", questions=[q]), result()])
    open_desk(page, desk)
    page.fill("#prompt", "ask me")
    page.click("#send")
    card = page.wait_for_selector(".card")
    assert "Claude asks" in card.inner_text()
    page.click(".card button.primary")                     # nothing picked yet
    assert "Pick an option" in page.locator(".card").inner_text()
    page.get_by_label("Split").check()
    radio, label = page.get_by_label("Split").bounding_box(), page.locator(".card label", has_text="Split").bounding_box()
    assert abs((radio["y"] + radio["height"] / 2) - (label["y"] + label["height"] / 2)) < 4     # radio beside its text
    shot(page, "5-question")
    page.click(".card button.primary")
    page.wait_for_selector("#log .summary")
    assert "decision=allow" in page.locator("#log").inner_text()


def test_stop_button(desk, page):
    desk["scripts"].extend([[init(), delta("A long answer"), wait_interrupt, delta(" that must not show"), result()],
                            [delta("fresh"), result()]])
    open_desk(page, desk)
    page.fill("#prompt", "write a lot")
    page.click("#send")
    page.wait_for_selector("#log .claude")
    assert page.locator("#stop").is_enabled()
    page.click("#stop")
    page.wait_for_selector("#log .summary")
    assert page.locator("#log .summary").inner_text().startswith("Stopped")
    assert "must not show" not in page.locator("#log").inner_text()
    assert page.locator("#stop").is_disabled()
    page.fill("#prompt", "again")
    page.click("#send")
    page.wait_for_selector("#log .claude:has-text('fresh')")


def test_render_needs_ok_on_page(desk, page):
    yaml_path = desk["root"] / ".desk" / "desk.yaml"
    yaml_path.write_text(yaml_path.read_text(encoding="utf-8") + f"render: '\"{sys.executable}\" \"{FAKE_RENDER}\"'\n", encoding="utf-8")
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="tidy the README").click()
    page.wait_for_selector(".ask")
    assert "fake_render.py" in page.locator(".ask code").inner_text()
    shot(page, "6-render-ok")
    page.get_by_role("button", name="Allow for this project").click()
    page.frame_locator("#frame").get_by_text("rendered TODO.md").wait_for(timeout=10000)
    assert "rendered just now" in page.locator("#docbar").inner_text()


def test_phone_width_has_no_side_scroll(desk, page):
    page.set_viewport_size({"width": 390, "height": 844})
    open_desk(page, desk)
    page.locator("#tabbar button[data-tab=browse]").click()         # spec-005: one pane at a time
    nav_width = page.evaluate("document.getElementById('nav').getBoundingClientRect().width")
    assert nav_width >= 380                                    # full width, not a 340 px column
    page.locator("#nav li.doc", has_text="Alpha feature").first.click()
    page.frame_locator("#frame").get_by_text("Alpha feature").first.wait_for(timeout=10000)
    assert page.locator("#nav").is_hidden()                   # the document opens on the Home tab
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "7-phone")


def test_page_without_token_says_so(desk, page):
    page.goto(desk["url"].split("?")[0])
    page.wait_for_selector("#msg:has-text('Live updates refused')", timeout=5000)


def test_long_navigator_scrolls_on_its_own(desk, page):
    for n in range(3, 80):
        spec = desk["root"] / "specs" / f"{n:03d}-more" / "spec.md"
        spec.parent.mkdir(parents=True)
        body = [f"# spec-{n:03d} - More", "", "**Status:** Draft", "", "| a | b | c |", "|---|---|---|", "| " + "x" * 300 + " | y | z |"]
        spec.write_text(chr(10).join(body), encoding="utf-8")
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="spec-079").click()
    page.frame_locator("#frame").get_by_text("spec-079").first.wait_for(timeout=10000)
    frame_box = page.locator("#frame").bounding_box()
    assert frame_box["y"] + frame_box["height"] <= 900 + 1          # the document fits the window
    assert page.evaluate("document.querySelector('nav').scrollHeight > document.querySelector('nav').clientHeight")
    assert page.evaluate("document.documentElement.scrollHeight <= window.innerHeight + 1")
    wide = page.frame_locator("#frame").locator("table")
    assert wide.evaluate("t => t.getBoundingClientRect().right <= document.documentElement.clientWidth + 1")
    shot(page, "8-long-nav")
