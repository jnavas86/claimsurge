"""Follows the agents on an open claim while they work, at desktop and phone size, and takes screenshots. Each step
appears as they log it, with who decided it and why, and a pulsing row says what they're doing now. The made-up agents
are held at each model call, so every moment can be checked. No model is called.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_live_log.py
"""

import threading
import time

import pytest
import uvicorn
from playwright.sync_api import expect

from app import cases, sample_data
from app.agents import team
from app.api.cases import agent_team
from app.main import create_app
from app.store import working_store
from tests.browser.test_decision_view import PANEL, Benchmarked, open_case, shot
from tests.browser.test_shell import (  # noqa: F401 (the fixtures)
    DESIGN_PROBLEMS, SHOTS, ScriptedAssistant, ScriptedCoordinator, browser, demo_control, free_port, page, size,
    switch_to,
)
from tests.fake_cosmos import fake_claims_system
from tests.held import Gate, held

CASE = "CS-2026-00440"  # Lucia Ibarra's: the estimate charges for windows no picture shows
LUCIA = {"x-claimsurge-person": "policyholder-lucia"}


@pytest.fixture
def live():
    """The app in local mode with the storm loaded, on a free port, and made-up agents held at each model call."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    store = working_store.in_memory()
    cases.open_cases(claims, store)
    gate = Gate()
    agents = team.Team(held(gate, ScriptedCoordinator(), "run"), held(gate, Benchmarked(), "read"),
                       held(gate, ScriptedAssistant(), "write"))
    app = create_app(True, claims=claims, store=store)
    app.dependency_overrides[agent_team] = lambda: agents
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", store, gate
    server.should_exit = True
    thread.join()


def shot_as_is(page, size, name):
    """A screenshot of what's in view now, without scrolling back to the top."""
    page.mouse.move(0, 0)
    page.evaluate("document.fonts.ready.then(() => null)")
    page.screenshot(path=SHOTS / f"{size}-{name}.jpg", quality=82)


def test_each_step_appears_as_the_agents_take_it(page, live, size):
    url, store, gate = live
    open_case(page, url, CASE)  # before anything has arrived
    log = page.get_by_role("region", name="Claim history")
    rows, now, panel = log.get_by_role("listitem"), log.get_by_role("status"), page.locator(PANEL)
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text("Opened the case")

    page.request.post(f"{url}/api/policyholder/answer", headers=LUCIA,
                      data={"damaged": True, "livable": True, "photos": ["photo_roof"]})
    gate.reached()  # the coordinator is choosing

    # The open screen notices the work by itself, and reads what arrived.
    expect(now).to_contain_text("Choosing the next step…", timeout=7000)
    expect(now).to_contain_text("Agent · now")
    expect(rows).to_have_count(4)  # opened, her answer, the claim filed, then the rules' checklist
    expect(rows.nth(1)).to_contain_text("Confirmed the home is damaged and can be lived in. Sent 1 photo: “Roof”.")
    expect(rows.nth(2)).to_contain_text("Filed the claim in the claims system.")
    expect(rows.nth(3)).to_contain_text("Rule ·")
    expect(rows.nth(3)).to_contain_text("Why: The policyholder confirmed damage.")
    expect(panel).to_contain_text("The recommendation appears here when the agents finish.")
    expect(panel).to_contain_text("The agents are working on this claim.")
    expect(panel).not_to_contain_text("gave no answer")

    gate.release()
    gate.reached()  # the evidence agent is reading
    expect(now).to_contain_text("Evidence agent", timeout=3000)
    expect(now).to_contain_text("Reading 2 pictures from above, 1 photo, the statement and the estimate…")
    expect(rows).to_have_count(5)
    expect(rows.nth(4)).to_contain_text("Agent ·")
    expect(rows.nth(4)).to_contain_text("Why: Something has arrived")

    # The step in progress has the pulsing dot in place of its mark's spark, still when motion is reduced.
    expect(now.locator("svg")).to_have_count(0)
    dot = now.locator("[aria-hidden=true] [aria-hidden=true]")
    expect(dot).to_have_css("animation-name", "none")  # this page asks for reduced motion
    page.emulate_media(reduced_motion="no-preference")
    expect(dot).not_to_have_css("animation-name", "none")
    page.emulate_media(reduced_motion="reduce")

    see_steps = panel.get_by_role("button", name="See the steps below")
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    if size == "phone":  # the history sits below the claim
        shot(page, size, "mid-run", full_page=False)
        see_steps.click()
        expect(log.get_by_role("heading")).to_be_focused()
        shot_as_is(page, size, "mid-run-log")
    else:  # the history sits beside the claim
        expect(see_steps).to_be_hidden()
        shot(page, size, "mid-run")

    gate.release()
    gate.reached()  # the policyholder assistant is writing
    expect(now).to_contain_text("Writing a message to the policyholder…", timeout=3000)
    expect(rows).to_have_count(7)
    expect(rows.nth(5)).to_contain_text("Read 2 pictures from above")
    expect(rows.nth(6)).to_contain_text("Asked the policyholder assistant for:")

    gate.release()
    expect(rows).to_have_count(9, timeout=3000)
    expect(now).to_be_empty()
    expect(rows.nth(8)).to_contain_text("Why: Waiting for the policyholder's photos of the windows.")
    expect(panel).to_contain_text("Not ready yet")
    expect(panel).not_to_contain_text("working on this claim")
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "done")

    # The claim was read when it was opened, when the work started and when it finished. Checking for new steps
    # isn't an open.
    opened = [entry for entry in store.access_log()
              if entry["role"] == "desk adjuster" and entry["outcome"] == "opened"]
    assert len(opened) == 3, opened

    switch_to(page, "Supervisor")
    expect(demo_control(page).get_by_role("button", name="Play the sample answers")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "supervisor-demo-control")
    switch_to(page, "Desk adjuster")
    expect(page.get_by_role("region", name="Not ready yet")).to_be_visible()
    if size == "desktop":  # on a phone this sentence is below the whole list
        shot(page, size, "queue", full_page=False)
