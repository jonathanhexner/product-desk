"""Layouts and roles in a real browser (W6, R14): role picker opens briefs at that role's tab, pinned
documents, navigator show / hide, the chat open / close panel in every role, pane widths; all kept across reloads."""

import pytest

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (fixtures)
from tests.helpers.fake_sdk import ask_tool, init, result

pytest.importorskip("playwright.sync_api")

# Like a real layered brief: the CEO layer always shows; the hash picks one deeper tab at load.
BRIEF = """<!doctype html><html><head><meta charset="utf-8"><title>Alpha brief</title></head><body>
<section id="top"><h1>Alpha brief</h1></section>
<section id="eng" hidden><h2>Engineering layer</h2></section>
<section id="arch" hidden><h2>Architecture layer</h2></section>
<script>
var h = (location.hash || '').slice(1), pick = ['eng', 'arch'].indexOf(h) >= 0 ? h : 'eng';
['eng', 'arch'].forEach(function(k){ document.getElementById(k).hidden = k !== pick; });
</script></body></html>"""
BRIEF_PATH = "specs/001-alpha/brief.html"


def pin_brief(page, desk):
    """Write the brief and pin it through the prefs API, as the Pin button would."""
    (desk["root"] / "specs" / "001-alpha" / "brief.html").write_text(BRIEF, encoding="utf-8")
    base = desk["url"].split("?")[0]
    pid = page.request.get(base + "api/projects").json()[0]["id"]
    assert page.request.put(base + "api/prefs", data={"pinned": {pid: [BRIEF_PATH]}}).ok


def open_brief(page):
    page.locator("#pinned li.doc", has_text="brief.html").click()
    frame = page.frame_locator("#frame")
    frame.locator("h1").wait_for(timeout=10000)
    return frame


def test_role_opens_brief_layer(desk, page):
    pin_brief(page, desk)
    open_desk(page, desk)
    page.wait_for_selector("#role option[value=arch]", state="attached")
    page.select_option("#role", "arch")
    frame = open_brief(page)
    frame.locator("#arch").wait_for(state="visible", timeout=5000)
    assert frame.locator("#eng").is_hidden()
    shot(page, "w6-1-role-arch")
    page.select_option("#role", "eng")                         # switching role reopens the brief at the new tab
    page.frame_locator("#frame").locator("#eng").wait_for(state="visible", timeout=5000)
    assert page.frame_locator("#frame").locator("#arch").is_hidden()
    assert page.locator("#chat").is_visible()                  # no role hides the chat
    page.reload()
    page.wait_for_selector("#pinned li.doc")
    assert page.locator("#role").input_value() == "eng"        # the role is remembered
    assert page.errors == []


def test_pin_button_adds_and_removes(desk, page):
    open_desk(page, desk)
    assert page.locator("#pinned").count() == 0
    page.locator("nav li.doc", has_text="Alpha feature").first.click()
    page.wait_for_selector("#pinbtn")
    page.click("#pinbtn")
    page.wait_for_selector("#pinned li.doc")
    assert page.locator("#pinbtn").inner_text() == "Unpin"
    page.reload()
    page.wait_for_selector("#pinned li.doc")                   # kept in prefs
    page.locator("#pinned li.doc").click()
    page.wait_for_selector("#pinbtn:has-text('Unpin')")
    page.click("#pinbtn")
    page.wait_for_selector("#pinned", state="detached")


def test_chat_panel_opens_and_closes_and_is_remembered(desk, page):
    desk["scripts"].append([init(), ask_tool("Edit", file_path=str(desk["root"] / "TODO.md"), new_string="x"), result()])
    open_desk(page, desk)
    assert page.locator("#chattoggle").get_attribute("aria-pressed") == "true"
    page.fill("#prompt", "tidy TODO")
    page.click("#send")
    page.wait_for_selector(".card")
    page.click("#chattoggle")                                  # close the panel
    assert page.locator("#chat").is_hidden()
    assert "1 waiting" in page.locator("#chattoggle").inner_text()     # a waiting approval still shows
    doc_box = page.locator("#doc").bounding_box()
    assert doc_box["x"] + doc_box["width"] > 1400 - 20         # the document takes the room
    shot(page, "w6-2-chat-closed")
    page.reload()
    page.wait_for_selector("nav li.doc")
    page.wait_for_function("document.getElementById('chattoggle').getAttribute('aria-pressed') === 'false'")
    assert page.locator("#chat").is_hidden()
    for role in ("ceo", "arch", ""):                           # every role offers the panel; none forces it
        page.select_option("#role", role)
        assert page.locator("#chattoggle").is_visible() and page.locator("#chat").is_hidden()
    page.click("#chattoggle")
    page.locator(".card").wait_for()                           # reopened with the approval still there
    assert page.locator("#chattoggle").inner_text().strip() == "Chat"
    page.locator(".card").get_by_role("button", name="Approve").click()
    page.wait_for_selector("#log .summary")


def test_hide_navigator_and_resize_chat(desk, page):
    open_desk(page, desk)
    page.click("#navtoggle")
    assert page.locator("nav").is_hidden()
    split = page.locator(".split[data-pane=chat]").bounding_box()
    y = split["y"] + split["height"] / 2
    page.mouse.move(split["x"] + 3, y)
    page.mouse.down()
    page.mouse.move(800, y, steps=5)
    page.mouse.up()
    width = page.locator("#chat").bounding_box()["width"]
    assert 560 < width < 640                                    # 1400 - 800, within the splitter's few px
    page.wait_for_function("fetch('/api/prefs').then(r => r.json()).then(p => !!p.layout.chat_width)")
    page.reload()
    page.wait_for_selector("#chattoggle[aria-pressed=true]")
    page.wait_for_function("document.body.classList.contains('chat-sized')")
    assert page.locator("nav").is_hidden()
    assert abs(page.locator("#chat").bounding_box()["width"] - width) < 2
    shot(page, "w6-3-no-nav-wide-chat")
    page.dblclick(".split[data-pane=chat]")                    # back to the default width
    page.wait_for_function("!document.body.classList.contains('chat-sized')")
    page.click("#navtoggle")
    assert page.locator("nav").is_visible()
    assert page.errors == []


def test_phone_width_layout_controls_fit(desk, page):
    page.set_viewport_size({"width": 390, "height": 844})
    open_desk(page, desk)
    assert page.locator("#chattoggle").is_hidden()             # spec-005: tabs replace the pane toggles on a phone
    assert page.locator("#chat").is_hidden()
    page.locator("#tabbar button", has_text="Chat").click()
    assert page.locator("#chat").is_visible() and page.locator("#doc").is_hidden()
    assert page.locator(".split").first.is_hidden()            # no splitters on a phone
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "w6-4-phone")
