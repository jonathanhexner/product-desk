"""Ask mode in a real browser (spec-003 R1-R6): toggle, pick, About chip, frame check, markdown."""

import os
import sys
import time

import pytest

from tests.e2e.test_desk_e2e import FAKE_RENDER, desk, open_desk, page, shot  # noqa: F401  (fixtures)
from tests.helpers.fake_sdk import ask_tool, delta, init, result

pytest.importorskip("playwright.sync_api")

PAGE = """<html><body><h1 id="top">Alpha feature</h1>
<h2 id="req">2. Requirements</h2>
<table><tr><td>R1</td><td>Toggle on the bar</td></tr></table>
<button id="b" onclick="this.textContent='pressed'">Press</button> <a id="l" href="#far">jump</a>
<svg width="220" height="60"><g class="node" id="n1"><rect width="120" height="40" fill="#eee"/><text x="10" y="18">Watcher</text><text x="10" y="34">watcher.py</text></g></svg>
<div style="height:2000px"></div><p id="far">far away</p></body></html>"""


def html_doc(desk):
    """Alpha's spec shown as HTML: a render command in desk.yaml and a fresh spec.html beside spec.md."""
    yaml_path = desk["root"] / ".desk" / "desk.yaml"
    yaml_path.write_text(yaml_path.read_text(encoding="utf-8") + f"render: '\"{sys.executable}\" \"{FAKE_RENDER}\"'\n", encoding="utf-8")
    html = desk["root"] / "specs" / "001-alpha" / "spec.html"
    html.write_text(PAGE, encoding="utf-8")
    later = time.time() + 5
    os.utime(html, (later, later))


def open_alpha(page, desk):
    html_doc(desk)
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="Alpha feature").first.click()
    frame = page.frame_locator("#frame")
    frame.locator("#b").wait_for(timeout=10000)
    return frame


def ask_on(page):
    page.click("#asktoggle")
    assert page.get_attribute("#asktoggle", "aria-pressed") == "true"
    page.wait_for_timeout(150)                         # the mode message reaches the frame


def about(page, before=""):
    """The About chip's text, once a pick has reached the desk page (postMessage is async)."""
    page.wait_for_function("b => { const t = document.getElementById('aboutwhat').textContent; return t && t !== b; }",
                           arg=before, timeout=3000)
    return page.locator("#aboutwhat").inner_text()


def test_off_leaves_clicks_alone(desk, page):
    frame = open_alpha(page, desk)
    assert page.get_attribute("#asktoggle", "aria-pressed") == "false"
    frame.locator("#b").click()
    assert frame.locator("#b").inner_text() == "pressed"
    assert page.locator("#about").is_hidden()
    assert page.errors == []


def test_esc_leaves_ask_mode(desk, page):
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("#top").click()                      # focus inside the document
    frame.locator("body").press("Escape")
    page.wait_for_function("document.getElementById('asktoggle').getAttribute('aria-pressed') === 'false'", timeout=3000)
    ask_on(page)
    page.keyboard.press("Escape")                      # focus on the desk page
    assert page.get_attribute("#asktoggle", "aria-pressed") == "false"
    frame.locator("#b").click()                        # back to normal clicks
    assert frame.locator("#b").inner_text() == "pressed"


def test_click_picks_not_follows(desk, page):
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("#b").click()
    assert frame.locator("#b").inner_text() == "Press"                     # the button's own handler didn't run
    first = about(page)
    assert "button" in first
    frame.locator("#l").click()
    assert frame.locator("html").evaluate("() => window.scrollY") == 0     # the link wasn't followed
    assert "link" in about(page, first)
    shot(page, "ask-1-pick")


def test_target_names_section_and_node(desk, page):
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("td", has_text="Toggle on the bar").click()
    what = about(page)
    assert what == "specs/001-alpha/spec.html › 2. Requirements › table row"
    assert "R1" in page.locator("#aboutquote").inner_text() and "Toggle on the bar" in page.locator("#aboutquote").inner_text()
    frame.locator("svg text").first.click()
    assert about(page, what).endswith('diagram box "Watcher watcher.py"')       # label parts keep a space
    shot(page, "ask-2-diagram")
    assert page.errors == []


def test_markdown_document_pickable(desk, page):
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="tidy the README").click()
    frame = page.frame_locator("#frame")
    frame.get_by_text("tidy the README").first.wait_for(timeout=10000)
    ask_on(page)
    frame.locator("li", has_text="tidy the README").first.click()
    what = about(page)
    assert what.startswith("TODO.md") and what.endswith("list item")


def test_message_from_other_window_ignored(desk, page):
    open_alpha(page, desk)
    ask_on(page)
    page.evaluate("window.postMessage({deskAsk: 'pick', target: {kind: 'heading', text: 'forged'}}, '*')")
    page.evaluate("""() => { const f = document.createElement('iframe'); f.srcdoc =
        "<script>parent.postMessage({deskAsk: 'pick', target: {kind: 'heading', text: 'forged'}}, '*')<\\/script>";
        document.body.appendChild(f); }""")
    page.wait_for_timeout(400)
    assert page.locator("#about").is_hidden()


def test_pick_does_not_send(desk, page):
    desk["scripts"].append([init(), delta("It turns Ask mode on."), result(cost=0.01)])
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("td", has_text="Toggle on the bar").click()
    about(page)
    page.wait_for_timeout(300)
    assert page.locator("#log .you").count() == 0 and page.locator("#about").is_visible()
    page.click("#askbtn")                                                   # no words yet: still nothing sent
    assert page.locator("#log .you").count() == 0
    page.fill("#prompt", "what does this do?")
    page.click("#askbtn")
    page.wait_for_selector("#log .summary")
    sent = page.locator("#log .you").inner_text()
    assert 'section "2. Requirements"' in sent and sent.rstrip().endswith("what does this do?")
    assert "It turns Ask mode on." in page.locator("#log .claude").inner_text()
    assert page.locator("#about").is_hidden()
    shot(page, "ask-3-answer")
    assert page.errors == []


def test_enter_picks_focused_element(desk, page):
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("#b").focus()
    frame.locator("#b").press("Enter")
    assert "button" in about(page)
    assert frame.locator("#b").inner_text() == "Press"


def test_edit_goes_through_approve(desk, page):
    """R7 with a fake agent: Edit names the .md, the change waits for Approve, the page refreshes after it."""
    md = desk["root"] / "specs" / "001-alpha" / "spec.md"
    desk["scripts"].append([init(), ask_tool("Edit", file_path=str(md), new_string="x"), result()])
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("#top").click()
    about(page)
    page.fill("#prompt", "add (edited) to the title")
    page.click("#editbtn")
    card = page.wait_for_selector(".card")
    assert "Claude wants to use Edit" in card.inner_text() and "spec.md" in card.inner_text()
    assert "Edit specs/001-alpha/spec.md" in page.locator("#log .you").inner_text()
    page.locator(".card").get_by_role("button", name="Approve").click()
    page.wait_for_selector("#log .summary")
    html = desk["root"] / "specs" / "001-alpha" / "spec.html"                 # what the render would write
    html.write_text(PAGE.replace("Alpha feature</h1>", "Alpha feature (edited)</h1>"), encoding="utf-8")
    later = time.time() + 10
    os.utime(html, (later, later))
    page.frame_locator("#frame").get_by_text("Alpha feature (edited)").wait_for(timeout=5000)
    assert page.get_attribute("#asktoggle", "aria-pressed") == "true"           # Ask mode survives the refresh
    shot(page, "ask-4-edit-refreshed")
    assert page.errors == []


# --- spec-003 sync with spec-002 (closeout W7): both bridges in one frame, heading anchors, missing picker -------
def test_feedback_buttons_work_in_ask_mode(desk, page):
    """The feedback bar is the desk's own: in Ask mode a click on it opens the feedback note, not a pick."""
    frame = open_alpha(page, desk)
    ask_on(page)
    frame.locator("[data-desk-fb] button[data-kind=like]").first.click()
    page.wait_for_selector("#fbcompose:not([hidden])", timeout=3000)
    assert page.locator("#about").is_hidden()
    frame.locator("tr").first.click()                                       # picking still works
    assert about(page).endswith("table row")
    assert page.errors == []


def test_picked_text_leaves_out_desk_buttons(desk, page):
    frame = open_alpha(page, desk)
    frame.locator("[data-desk-fb]").first.wait_for(timeout=5000)
    text = frame.locator("body").evaluate("""() => { const q = document.createElement('blockquote');
        q.innerHTML = '<h3>Note</h3>Quoted words';
        const bar = document.createElement('div'); bar.setAttribute('data-desk-fb', 'note'); bar.setAttribute('data-desk-ask', '');
        bar.textContent = 'Like Dislike Question'; q.insertBefore(bar, q.childNodes[1]); document.body.appendChild(q);
        return window.__deskAsk.describe(q).text; }""")
    assert "Quoted words" in text and "Like" not in text


def test_markdown_headings_have_anchors(desk, page):
    """L4: markdown shown in the page gets heading ids, so Ask and feedback name a #anchor."""
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="Alpha feature").first.click()
    frame = page.frame_locator("#frame")
    frame.locator("h1").first.wait_for(timeout=10000)
    ids = frame.locator("h1, h2").evaluate_all("hs => hs.map(h => h.id)")
    assert ids and all(ids) and len(set(ids)) == len(ids)
    ask_on(page)
    frame.locator("h1").first.click()
    about(page)
    target = page.evaluate("DeskAsk.state().target")
    assert target["anchor"] == ids[0]


def test_missing_picker_says_so(desk, page):
    """L3: if ask_bridge.js can't load, markdown pages show no Ask toggle and the bar says why."""
    page.route("**/static/ask_bridge.js", lambda route: route.abort())
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="tidy the README").click()
    page.wait_for_selector("#docbar .askwarn", timeout=5000)
    assert page.locator("#asktoggle").count() == 0
    assert "did not load" in page.locator("#docbar .askwarn").inner_text()
