"""Walks task 18's screens at desktop and phone size and takes screenshots: claims the same agents prepared earlier,
offered, opened and labeled, and every screen once the day's limit on model use is reached. No model is called: the
prepared claims are the ones shipped in data\\prepared-claims.json.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser
"""

import threading
import time

import pytest
import uvicorn
from playwright.sync_api import expect

from app import cases, model_use, sample_data
from app.agents import team
from app.api.cases import agent_team
from app.main import create_app
from app.store import working_store
from tests.browser.test_decision_view import open_case, shot
from tests.browser.test_shell import (  # noqa: F401 (the fixtures)
    DESIGN_PROBLEMS, SHOTS, browser, free_port, open_my_home, page, size, switch_to,
)
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_claim_run import Assistant, Coordinator, Reader

PANEL = "section[aria-labelledby=decision-title]"
DESTROYED = "CS-2026-00432"  # prepared earlier


@pytest.fixture
def stormed():
    """The app in local mode with the storm loaded, on a free port: its address and the app."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    store = working_store.in_memory()
    cases.open_cases(claims, store)
    app = create_app(True, claims=claims, store=store)
    app.dependency_overrides[agent_team] = lambda: team.Team(Coordinator(), Reader(), Assistant())
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", app
    server.should_exit = True
    thread.join()


def test_a_claim_prepared_earlier_is_opened_and_labeled(page, stormed, size):
    url, _ = stormed
    page.goto(url)
    offered = page.get_by_role("region", name="Claims prepared earlier")
    expect(offered.get_by_role("listitem")).to_have_count(3)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    if size == "desktop":
        shot(page, size, "prepared-offered", full_page=False)
    else:  # below the queue on a phone
        offered.screenshot(path=SHOTS / f"{size}-prepared-offered.jpg", quality=82)

    offered.get_by_role("button", name="Open Yuki Marsh’s prepared claim").click()

    expect(page.get_by_role("heading", level=1)).to_have_text("Yuki Marsh")
    note = page.get_by_text("Prepared earlier: the same agents worked this claim on")
    expect(note).to_be_visible()
    expect(page.locator(PANEL)).to_contain_text("$290,000")
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "prepared-claim", full_page=False)

    page.get_by_role("link", name="← Your claims").click()
    row = page.get_by_role("link", name="Yuki Marsh")
    expect(row).to_contain_text("Prepared earlier")
    expect(offered.get_by_role("listitem")).to_have_count(2)
    shot(page, size, "prepared-in-the-queue", full_page=False)


def test_at_the_daily_limit_every_screen_says_why(page, stormed, size):
    url, app = stormed
    app.state.model_use.add(model_use.DAILY_LIMIT_USD)
    page.goto(url)
    # The banner's own words: the adjuster's question box says the first part too.
    notice = page.get_by_text("They start again at midnight UTC. Claims already checked, or prepared earlier,")
    expect(notice).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "limit-adjuster", full_page=False)

    switch_to(page, "Supervisor")
    expect(page.get_by_text("nothing more can be played until midnight UTC")).to_be_visible()
    expect(page.get_by_role("button", name="Play the sample answers")).to_have_count(0)
    expect(notice).to_be_visible()
    shot(page, size, "limit-supervisor", full_page=False)

    switch_to(page, "Policyholder")
    open_my_home(page)
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("radio", name="No, I can’t stay there").check()
    page.get_by_role("button", name="File my claim").click()
    expect(page.get_by_role("heading", name="Your claim is filed")).to_be_visible()
    expect(notice).to_be_visible()
    shot(page, size, "limit-policyholder", full_page=False)

    switch_to(page, "Desk adjuster")
    open_case(page, url, "CS-2026-00417")
    expect(page.get_by_role("list").filter(has_text=model_use.STOPPED)).to_be_visible()
    expect(notice).to_be_visible()
    shot(page, size, "limit-claim", full_page=size == "phone")  # on a phone the log is below the claim
    assert page.evaluate(DESIGN_PROBLEMS) == []
