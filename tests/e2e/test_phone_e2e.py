"""spec-005 in a real browser: phone tabs and the feature page drawn from a status file."""

import json

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (pytest fixtures)


def test_feature_page_on_a_phone_saves_an_answer(desk, page, sample_project):
    page.set_viewport_size({"width": 412, "height": 915})
    open_desk(page, desk)
    page.locator(".ws-project", has_text="Sample").click()                       # spec-009: projects, then timeline
    card = page.locator(".ws-feature", has_text="Search the notes")
    card.wait_for()
    assert "2 for you" in card.inner_text()
    card.click()
    page.wait_for_selector("#brief .br-ask")                          # spec-009 R11: the brief comes first
    assert page.locator(".ws-title").inner_text() == "Search the notes"
    assert "2 decisions for you" in page.locator(".br-ask .br-eyebrow").text_content()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "31-brief-phone")
    page.locator(".ft-dec[data-decision=d1] .ft-opt[data-option=live]").click()      # decide on the brief
    page.wait_for_selector(".br-taken li:has-text('Show results as you type?')")
    saved = json.loads((sample_project / ".desk/status/002-search.answers.json").read_text(encoding="utf-8"))
    assert saved["d1"]["choice"] == "live"

    page.locator(".ws-tab", has_text="Status").click()                # the full status page is one tab away
    page.wait_for_selector("#feature")
    assert page.locator(".ft-next .who-you").count() == 2 and page.locator(".ft-next .who-claude").count() == 1
    assert page.locator(".ft-life li.now").inner_text().startswith("Code reviewed")    # step 4 of the default lifecycle
    assert page.locator(".ft-stages li.st-now", has_text="you are here").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    shot(page, "30-feature-phone")

    page.locator(".ws-back").click()                                  # Status -> Brief
    page.wait_for_selector("#brief")
    page.locator(".ws-back").click()                                  # back to the timeline: one left for you
    page.wait_for_selector(".ws-feature:has-text('1 for you')")
    assert page.errors == []


def test_feature_page_follows_the_status_file(desk, page, sample_project):
    open_desk(page, desk)
    page.locator(".ws-project", has_text="Sample").click()
    page.locator(".ws-feature").click()
    page.locator(".ws-tab", has_text="Status").click()
    page.wait_for_selector("#feature")
    path = sample_project / ".desk/status/002-search.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["now"] = "Claude is writing the ranking tests."
    path.write_text(json.dumps(data), encoding="utf-8")                          # Claude updates the file
    page.wait_for_selector(".ft-now:has-text('ranking tests')", timeout=10000)
    assert page.errors == []


def test_chat_tab_badge_when_approval_waits(desk, page):
    page.set_viewport_size({"width": 412, "height": 915})
    open_desk(page, desk)
    page.evaluate("document.dispatchEvent(new CustomEvent('desk:event', {detail: {type: 'approval'}}))")
    assert page.locator("#tabbar [data-tab=chat] .tabbadge").inner_text() == "!"
    assert page.locator("#tabbar [data-tab=browse] .tabbadge").inner_text() == "3"     # spec-009: what needs you
    page.locator("#tabbar button[data-tab=chat]").click()
    assert page.locator("#tabbar [data-tab=chat] .tabbadge").inner_text() == ""
