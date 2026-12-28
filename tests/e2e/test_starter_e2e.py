"""spec-010 in a real browser at phone size: + New app sends the idea to the NEW project's chat, Open app appears
once the app exists, and a shell card leads with the plain sentence."""

from tests.e2e.test_desk_e2e import desk, open_desk, page, shot  # noqa: F401  (pytest fixtures)
from tests.helpers.fake_sdk import FakeClient, ask_tool, delta, init, result


def test_new_app_idea_goes_to_the_new_project_and_open_app_follows(desk, page, tmp_path, monkeypatch):
    apps = tmp_path / "apps"
    monkeypatch.setenv("PRODUCT_DESK_APPS", str(apps))
    page.set_viewport_size({"width": 390, "height": 844})
    open_desk(page, desk)                               # the sample project is selected, its socket is open
    FakeClient.instances.clear()
    desk["scripts"].append([init(), ask_tool("Bash", command="npm run thing", description="Check the page loads"),
                            delta("Built it."), result(cost=0.01)])
    page.get_by_role("button", name="+ New app").click()
    page.get_by_label("App name").fill("Tip Jar")
    page.get_by_label("What the app should do").fill("Count tips.")
    page.get_by_role("button", name="Create and start").click()
    card = page.locator("#cards .card")
    card.wait_for()
    assert "Claude wants to run a command" in card.inner_text() and "Check the page loads" in card.inner_text()
    assert not page.locator("#cards .card details code").is_visible()             # the command is one tap away
    shot(page, "60-new-app-card")
    prompted = [c for c in FakeClient.instances if c.prompts]
    assert len(prompted) == 1 and prompted[0].prompts == ["Count tips."]
    assert str(prompted[0].options.cwd).endswith("tip-jar")                       # the new project, not the sample
    page.locator("#cards button.primary").click()
    page.wait_for_function("document.getElementById('state').textContent === 'ready'")
    (apps / "tip-jar" / "index.html").write_text("<title>Tip Jar</title><h1>Tips</h1>", encoding="utf-8")
    page.evaluate("DeskPhone.show('home'); location.hash = '#/'")
    page.locator(".ws-project", has_text="Tip Jar").click()
    link = page.get_by_role("link", name="Open app ↗")
    link.wait_for()
    with page.context.expect_page() as opened:
        link.click()
    opened.value.wait_for_load_state()
    assert opened.value.title() == "Tip Jar"
    assert page.errors == []
