"""Code review panel and PRD-format badge in a real browser (spec-002 R9-R13), against a fake agent."""

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (pytest fixtures)
from tests.helpers.fake_sdk import delta, init, result
from tests.test_review import REVIEW, add_command, spec_folder


def test_findings_decisions_and_gate(desk, page):
    root = desk["root"]
    spec = spec_folder(root)
    add_command(root)
    desk["scripts"].extend([[init(), delta("Fixing M1."), result()], [delta("Reviewed."), result()]])
    open_desk(page, desk)

    alpha = page.locator("nav li.doc", has_text="Alpha feature").last                  # R13: fixture spec lacks sections
    assert "PRD format: missing 1. Objective" in alpha.locator(".prdwarn").get_attribute("title")

    page.locator("nav li.doc", has_text="Gamma").click()
    page.wait_for_selector("#review[open] tr[data-finding='H1']")
    panel = page.locator("#review")
    assert "3 findings, 1 open High" in panel.locator("summary").inner_text()
    assert page.locator("#revimpl").is_disabled()                                       # R12: open High blocks
    assert "H1" in page.locator("#revimpl").get_attribute("title")
    shot(page, "11-review-panel")

    h1 = panel.locator("tr[data-finding='H1']")
    h1.get_by_role("button", name="Waive H1").click()                                   # R11: a waiver needs a reason
    page.get_by_role("button", name="Confirm waiver").click()
    assert "needs a reason" in panel.locator(".waive").inner_text()
    page.fill("#waivereason", "accepted for the trial week")
    page.press("#waivereason", "Enter")
    page.wait_for_function("document.querySelector(\"#review tr[data-finding='H1'] .fstatus\").textContent.startsWith('Waived')")
    assert "accepted for the trial week" in (root / spec / "REVIEW.md").read_text(encoding="utf-8")
    assert page.locator("#revimpl").is_enabled()

    panel.locator("tr[data-finding='M1']").get_by_role("button", name="Fix M1").click()     # Fix sends a turn
    page.wait_for_selector("#log .you:has-text('Fix finding M1')")
    page.wait_for_selector("#log .summary")
    page.wait_for_function("document.querySelector(\"#review tr[data-finding='M1'] .fstatus\").textContent.startsWith('Fix requested')")

    page.locator("#revimpl").click()
    page.wait_for_function("document.querySelector('#review .revstatus').textContent.indexOf('Implemented') >= 0")
    assert "**Status:** Implemented" in (root / spec / "spec.md").read_text(encoding="utf-8")

    page.locator("#revrun").click()                                                     # R9: Run, then REVIEW.md opens
    page.wait_for_selector("#log .you:has-text('/code-review specs/003-gamma')")
    page.wait_for_function("document.querySelector('#docbar code').textContent === 'specs/003-gamma/REVIEW.md'")
    page.wait_for_selector("#review")                                                   # same spec folder: panel stays
    shot(page, "12-review-after-run")
    assert page.errors == []


def test_no_panel_outside_spec_folders(desk, page):
    open_desk(page, desk)
    page.locator("nav li.doc", has_text="tidy the README").click()
    page.frame_locator("#frame").get_by_text("tidy the README").first.wait_for(timeout=10000)
    page.wait_for_timeout(300)
    assert page.locator("#review").count() == 0
    assert REVIEW                                                                       # fixture shared with the unit tests
