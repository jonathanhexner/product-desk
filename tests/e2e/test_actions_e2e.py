"""One-click actions in a real browser (R13): plain click, `{input}` asks for text, `needs_approval` asks first."""

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (pytest fixtures)
from tests.helpers.fake_sdk import delta, init, result

ACTIONS_YAML = """
actions:
  - {label: Draft spec,  prompt: "/prd {input}"}
  - {label: Code review, prompt: "/code-review"}
  - {label: Push branch, prompt: "push the current branch", needs_approval: true}
"""


def test_action_buttons_send_turns(desk, page):
    yaml_path = desk["root"] / ".desk" / "desk.yaml"
    text = yaml_path.read_text(encoding="utf-8")
    yaml_path.write_text(text[:text.index("actions:")] + ACTIONS_YAML, encoding="utf-8")
    desk["scripts"].extend([[init(), delta("Reviewing."), result()],
                            [delta("Drafting."), result()],
                            [delta("Pushing."), result()]])
    open_desk(page, desk)
    page.wait_for_selector("#actions button.action")
    labels = page.locator("#actions button.action").all_inner_texts()
    assert [s.rstrip(" …") for s in labels] == ["Draft spec", "Code review", "Push branch"]

    page.locator("#actions").get_by_role("button", name="Code review").click()                       # plain action: sends at once
    page.wait_for_selector("#log .summary")
    assert page.locator("#log .you").last.inner_text() == "/code-review"

    page.locator("#actions").get_by_role("button", name="Draft spec").click()                        # {input}: asks for text first
    page.wait_for_selector("#actinput")
    page.locator(".actpanel button.primary").click()
    assert "Type the text" in page.locator(".actpanel").inner_text()
    page.fill("#actinput", "dark mode toggle")
    shot(page, "9-action-input")
    page.press("#actinput", "Enter")
    page.wait_for_selector("#log .you:has-text('/prd dark mode toggle')")
    page.wait_for_function("document.querySelectorAll('#log .summary').length === 2")
    assert page.locator(".actpanel").count() == 0

    page.locator("#actions").get_by_role("button", name="Push branch").click()                       # needs_approval: asks on the page
    panel = page.wait_for_selector(".actpanel")
    assert "asks before it runs" in panel.inner_text()
    shot(page, "10-action-approve")
    page.locator(".actpanel").get_by_role("button", name="Cancel").click()
    assert page.locator(".actpanel").count() == 0
    assert page.locator("#log .you").count() == 2                                 # cancel sent nothing
    page.locator("#actions").get_by_role("button", name="Push branch").click()
    page.locator(".actpanel").get_by_role("button", name="Yes, send").click()
    page.wait_for_selector("#log .you:has-text('push the current branch')")
    page.wait_for_function("document.querySelectorAll('#log .summary').length === 3")
    assert page.errors == []
