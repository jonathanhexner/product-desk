"""Like / Dislike / Question in a real browser (spec-002 R5, R6): buttons per section, note, feedback.md, Remove."""

import pytest

from tests.e2e.test_ask_e2e import html_doc
from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (fixtures)

pytest.importorskip("playwright.sync_api")

PAGE = """<html><body><h1 id="top">Alpha feature</h1>
<h2 id="obj">1. Objective</h2><p>Make it work.</p>
<h2 id="req">2. Requirements</h2>
<h3>2.1 Must</h3><p>Fast.</p>
<div data-feedback="Login mock" id="mock-login" style="border:1px solid #ccc;padding:8px">Login screen</div>
<button id="b" onclick="this.textContent='pressed'">Press</button>
</body></html>"""


def open_alpha(page, desk):
    html_doc(desk)
    spec = desk["root"] / "specs" / "001-alpha" / "spec.html"
    spec.write_text(PAGE, encoding="utf-8")
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="Alpha feature").first.click()
    frame = page.frame_locator("#frame")
    frame.locator("[data-desk-fb]").first.wait_for(timeout=10000)
    page.wait_for_selector("#fblist")
    return frame, spec


def feedback_md(desk):
    path = desk["root"] / "specs" / "001-alpha" / "feedback.md"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def test_buttons_on_each_section(desk, page):
    frame, spec = open_alpha(page, desk)
    bars = frame.locator("[data-desk-fb]")
    assert bars.count() == 4                                                    # two h2, one h3, one mock region
    assert [bars.nth(i).get_attribute("data-desk-fb") for i in range(4)] == ["obj", "req", "21-must", "mock-login"]
    for i in range(4):
        assert bars.nth(i).locator("button").all_inner_texts() == ["Like", "Dislike", "Question"]
    assert frame.locator("#req").inner_text() == "2. Requirements"           # the heading's own text is unchanged
    assert frame.locator("h1 + [data-desk-fb]").count() == 0                  # h1 is the title, not a section
    assert spec.read_text(encoding="utf-8") == PAGE                            # nothing written to the document
    assert "Feedback (0)" in page.locator("#fblist summary").inner_text()
    shot(page, "fb-1-buttons")
    assert page.errors == []


def test_like_with_note_saved_and_removed(desk, page):
    frame, spec = open_alpha(page, desk)
    frame.locator("[data-desk-fb='req'] button[data-kind=like]").click()
    page.wait_for_selector("#fbcompose:not([hidden])")
    assert page.locator("#fbwhat").inner_text() == "Like on 2. Requirements"
    assert feedback_md(desk) == ""                                             # a click alone writes nothing
    page.fill("#fbnote", "Clear and testable")
    page.press("#fbnote", "Enter")
    page.wait_for_function("document.querySelector('#fblist summary').textContent.startsWith('Feedback (1)')")
    text = feedback_md(desk)
    assert "| like | specs/001-alpha/spec.md#req" in text and "> Clear and testable" in text
    assert spec.read_text(encoding="utf-8") == PAGE
    frame.locator("[data-desk-fb='req'] button[data-kind=like]", has_text="Like 1").wait_for(timeout=3000)
    page.click("#fblist summary")
    item = page.locator("#fblist li.fbitem")
    assert item.count() == 1 and "Clear and testable" in item.inner_text()
    shot(page, "fb-2-saved")
    item.locator("button.fbremove").click()
    page.wait_for_function("document.querySelector('#fblist summary').textContent.startsWith('Feedback (0)')")
    assert "Clear and testable" not in feedback_md(desk)
    frame.locator("[data-desk-fb='req'] button[data-kind=like]", has_text="Like").wait_for(timeout=3000)
    assert frame.locator("[data-desk-fb='req'] button[data-kind=like]").inner_text() == "Like"
    assert page.errors == []


def test_question_without_note_and_cancel(desk, page):
    frame, _ = open_alpha(page, desk)
    frame.locator("[data-desk-fb='mock-login'] button[data-kind=dislike]").click()
    page.wait_for_selector("#fbcompose:not([hidden])")
    page.click("#fbcancel")
    assert page.locator("#fbcompose").is_hidden() and feedback_md(desk) == ""
    frame.locator("[data-desk-fb='obj'] button[data-kind=question]").click()
    page.wait_for_selector("#fbcompose:not([hidden])")
    page.click("#fbsave")                                                       # the note is optional
    page.wait_for_function("document.querySelector('#fblist summary').textContent.startsWith('Feedback (1)')")
    assert "| question | specs/001-alpha/spec.md#obj\nSection: 1. Objective\nStatus: open" in feedback_md(desk)


def test_forged_pick_from_page_ignored(desk, page):
    """Only the shown document's frame can pick a section, and even then nothing is saved without Save."""
    open_alpha(page, desk)
    page.evaluate("window.postMessage({deskFeedback: 'pick', kind: 'like', target: {anchor: 'x', heading: 'forged'}}, '*')")
    page.wait_for_timeout(300)
    assert page.locator("#fbcompose").is_hidden()


def test_markdown_document_has_buttons(desk, page):
    root = desk["root"]
    (root / "specs" / "002-beta" / "spec.md").write_text("# spec-002 — Beta feature\n\n## Goal\n\nText.\n\n### Detail\n\nMore.\n",
                                                         encoding="utf-8")
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="Beta feature").first.click()
    frame = page.frame_locator("#frame")
    frame.locator("h2, pre").first.wait_for(timeout=10000)
    if frame.locator("h2").count() == 0:
        pytest.skip("marked.js didn't load (no network); markdown shows as plain text")
    frame.locator("[data-desk-fb]").first.wait_for(timeout=5000)
    assert [b.get_attribute("data-desk-fb") for b in frame.locator("[data-desk-fb]").all()] == ["goal", "detail"]
    frame.locator("[data-desk-fb='goal'] button[data-kind=dislike]").click()
    page.wait_for_selector("#fbcompose:not([hidden])")
    page.fill("#fbnote", "too short")
    page.click("#fbsave")
    page.wait_for_function("document.querySelector('#fblist summary').textContent.startsWith('Feedback (1)')")
    text = (root / "specs" / "002-beta" / "feedback.md").read_text(encoding="utf-8")
    assert "| dislike | specs/002-beta/spec.md#goal" in text
