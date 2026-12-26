"""spec-009 in a real browser: projects, timeline, feature tabs, back and breadcrumbs, notes, feature chat."""

import json

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (pytest fixtures)


def test_projects_timeline_feature_and_back(desk, page, sample_project):
    open_desk(page, desk)
    assert page.locator(".ws-title").inner_text() == "Your projects"              # owner r1: start on the projects
    assert page.locator("#needs .ws-notice").count() == 3                          # side bar: what needs you
    page.locator(".ws-project", has_text="Sample").click()
    page.wait_for_selector(".ws-sec.done .ws-day")
    assert "Notes indexed" in page.locator(".ws-sec.done").inner_text()            # history from the status file
    assert page.locator(".ws-crumbs [aria-current]").inner_text() == "Sample"
    shot(page, "40-timeline")
    page.locator(".ws-feature", has_text="Search the notes").click()
    page.wait_for_selector("#brief")
    tabs = page.locator(".ws-tab").all_inner_texts()
    assert tabs[:4] == ["Brief", "Status", "PRD", "Views · 2"] and "Opinions" in tabs[-2]
    brief = page.locator("#brief")
    assert brief.locator(".br-ask h3").inner_text() == "Show results as you type?"   # the ask comes first
    assert "Recommended: As you type" in brief.inner_text()
    assert brief.locator(".br-sec.br-chart h3").text_content().startswith("Key chart: A search, step by step")
    assert brief.locator(".br-personas .br-pcard").count() == 7
    assert brief.locator(".br-deeper .br-chip", has_text="PRD").count() == 1
    shot(page, "41-brief")
    page.locator(".ws-tab", has_text="Views").click()
    page.locator(".ws-vchip", has_text="A search").click()
    page.wait_for_selector(".ws-tabbody iframe.embedded")
    assert page.url.endswith("/f/002-search/v0")
    page.frame_locator(".ws-tabbody iframe.embedded").locator(".mermaid svg").wait_for(timeout=15000)
    page.fill(".ws-noteline input", "the flow misses the empty result")
    page.locator(".ws-save").click()
    page.wait_for_selector(".ws-save:has-text('Saved')")
    notes = json.loads((sample_project / ".desk/notes/002-search.json").read_text(encoding="utf-8"))
    assert notes[0]["about"] == "A search, step by step"
    page.go_back()                                                                 # the browser's back works
    page.wait_for_selector(".ws-tab[aria-selected=true]:has-text('Views')")
    page.locator(".ws-back").click()
    page.wait_for_selector("#brief")
    page.locator(".ws-back").click()
    page.wait_for_selector(".ws-feature")
    page.locator(".ws-crumbs a", has_text="Projects").click()
    page.wait_for_selector(".ws-project")
    assert page.errors == []


def test_chat_about_a_feature_sends_its_id(desk, page):
    open_desk(page, desk)
    page.goto(desk["url"] + "#/p/" + page.evaluate("document.getElementById('proj').value") + "/f/002-search")
    page.wait_for_selector("#brief")
    page.locator(".ws-chat").click()
    assert "002-search" in page.locator("#aboutfeature").inner_text()
    assert page.evaluate("DeskWorkspace.about()") == "002-search"
    page.locator("#aboutfeature .ws-x").click()
    assert page.evaluate("DeskWorkspace.about()") == ""
    assert page.errors == []
