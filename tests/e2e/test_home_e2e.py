"""Home screen in a real browser (spec-004): board from status columns, list counts, actions, Home button."""

from tests.e2e.test_desk_e2e import desk, page, shot  # noqa: F401  (pytest fixtures)
from tests.e2e.test_desk_e2e import open_desk as open_projects


def open_desk(pg, desk):
    """spec-009: the desk opens on the projects; the spec-004 home is a project's "Everything"."""
    open_projects(pg, desk)
    pg.wait_for_selector("#ws .ws-project .ws-chips")              # the projects screen has finished drawing
    pg.locator(".ws-project").first.click()
    pg.locator(".ws-link", has_text="Everything").click()
    pg.wait_for_selector("#home")
from tests.helpers.fake_sdk import delta, init, result


def test_home_shows_board_lists_and_actions(desk, page):
    open_desk(page, desk)
    page.wait_for_selector("#home .hm-board")
    assert page.locator("#homebtn").get_attribute("aria-pressed") == "true"
    assert page.locator(".hm-proj.on b").inner_text() == "Sample"
    roadmap = page.locator(".hm-board", has_text="Roadmap")
    assert roadmap.locator(".hm-lane.ln-done .hm-card", has_text="Alpha feature").count() == 1   # Implemented
    assert roadmap.locator(".hm-lane.ln-plan .hm-card", has_text="Beta feature").count() == 1    # Draft
    todo = page.locator(".hm-list", has_text="TODO")
    assert todo.locator(".hm-big").inner_text().isdigit()
    shot(page, "20-home")

    roadmap.locator(".hm-card", has_text="Alpha feature").click()                 # a card opens its document
    page.wait_for_selector("#frame")
    assert page.locator("#home").count() == 0
    assert page.locator("#homebtn").get_attribute("aria-pressed") == "false"

    page.locator("#homebtn").click()                                  # spec-009: Home is the project's timeline
    page.wait_for_selector("#ws .ws-feature")
    assert page.locator("#frame").count() == 0
    assert page.errors == []


def test_home_action_starts_the_chat_action(desk, page):
    desk["scripts"].append([init(), delta("Reviewing."), result()])
    open_desk(page, desk)
    page.wait_for_selector("#actions button.action")
    page.locator(".hm-act", has_text="Code review").click()
    page.wait_for_selector("#log .summary")
    assert page.locator("#log .you").last.inner_text() == "/code-review"
    assert page.errors == []


def test_home_lane_keywords(desk, page):
    open_desk(page, desk)
    lane = lambda s: page.evaluate("s => DeskHome.lane(s)", s)                    # noqa: E731
    assert lane("In Progress - P0 done") == "doing"
    assert lane("Implemented 2026-10-23, P3 open") == "done"
    assert lane("Shipped (v0.33.0)") == "done"
    assert lane("Partially shipped (v0.68.0)") == "doing"
    assert lane("Superseded by 0090") == "parked"
    assert lane("Code Review") == "review"
    assert lane("Draft 2026-11-06 - awaiting owner approval") == "plan"
    assert lane("something else") == "other"
