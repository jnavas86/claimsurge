"""Walks the SIU review (capability 8) at desktop and phone size, and takes screenshots: the held claims as the adjuster
sees them, in the queue, the batch and on the claim, the investigator's screen, and what the supervisor is told. No
model is called: the evidence agent answers as it did in task 11's benchmark, and a scripted stand-in plays the fraud
agent.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_siu_review.py
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import re
import threading
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import uvicorn
from playwright.sync_api import expect

from app import cases, demo_answers, sample_data, siu_review
from app.agents import team
from app.agents.policyholder_assistant import Written
from app.api.cases import agent_team
from app.main import create_app
from app.store import working_store
from tests.browser.test_decision_view import PANEL, Benchmarked, open_case, run
from tests.browser.test_decisions import BLACK_BUTTONS, shot_down_to
from tests.browser.test_shell import DESIGN_PROBLEMS, SHOTS, browser, free_port, page, size, switch_to  # noqa: F401
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_siu_review import Judge
from tests.sample_answers import confirm, read_claim

MARISOL = "CS-2026-00417"
STANDARD, UNLIVABLE = "CS-2026-00446", "CS-2026-00448"
# Compared in this order, so STANDARD's history holds the comparison agent's own step.
RING = [STANDARD, "CS-2026-00445", "CS-2026-00447", UNLIVABLE]
# The published fraud agent's words in the first run of docs/evaluation/fraud-benchmark.md.
REASON = ("All four estimates charge 2,800 sq ft of shingles, despite roof sizes ranging from 1,500 to 3,200 sq ft. The "
          "pictures show localized damage at some homes and extensive roof loss at another, so the same quantity does "
          "not fit the reported roof sizes and damage consistently.")
FINDING = "A second measurement puts the four roofs between 1,500 and 3,200 sq ft. The estimates don't match them."


class Asks:
    async def write(self, what, case):
        return Written("Could you please get a second estimate for the repair from a different contractor? It will help "
                       "us review your claim.",
                       {"model": "gpt-6-luna", "seconds": 1.0, "cost_usd": 0.00004, "outcome": "Answered"})


@pytest.fixture
def world():
    """The queue after the demo control, with the four matching claims compared: the app's address, store and clock."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    store = working_store.in_memory()
    cases.open_cases(claims, store)
    clock = SimpleNamespace(ahead=timedelta())
    now = lambda: datetime.now(timezone.utc) + clock.ahead  # noqa: E731
    app = create_app(True, claims=claims, store=store, now=now)
    crew = team.Team(None, Benchmarked(), Asks(), fraud=Judge(reason=REASON))
    app.dependency_overrides[agent_team] = lambda: crew
    for case in store.cases():
        if demo_answers.to_play(case):
            run(read_claim(claims, store, Benchmarked(), case))
    confirm(claims, store, MARISOL)
    run(read_claim(claims, store, Benchmarked(), store.case(MARISOL)))
    for case_id in RING:
        run(siu_review.compare(case_id, store, crew, now))
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", claims, store, clock
    server.should_exit = True
    thread.join()


def look(page, size, name, last, one_black=None):
    assert page.evaluate(BLACK_BUTTONS) == ([one_black] if one_black else [])
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot_down_to(page, size, name, last)


def pictures_loaded(page):
    for picture in page.locator("img").all():
        picture.scroll_into_view_if_needed()
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")


def history(page):
    return page.get_by_role("region", name="Claim history")


def test_the_adjuster_sees_what_is_held_in_the_queue_the_batch_and_on_the_claim(page, world, size):
    url, _, _, _ = world
    page.goto(url)

    expect(page.get_by_text("20 cases are open")).to_contain_text("4 claims have an SIU review open.")
    held = page.locator(f"main a[href='#{STANDARD}']")
    expect(held).to_contain_text("SIU review due")
    expect(held).to_contain_text("The repair is on hold for SIU review")
    batch = page.get_by_role("region", name="Approve together")
    batch.get_by_role("button", name=re.compile("^Review")).click()
    expect(batch.get_by_role("list", name="Checks for Caleb Abara")).to_have_count(0)
    failed = page.locator(f"main a[href='#{UNLIVABLE}']")
    expect(failed).to_contain_text("Failed: no SIU review is open (one is open, due")
    look(page, size, "queue-with-a-review", failed, batch.get_by_role("button", name=re.compile("^Approve")).inner_text())

    open_case(page, url, UNLIVABLE)
    panel = page.locator(PANEL)
    expect(panel).to_contain_text("The repair is on hold for SIU review. This advance doesn’t rely on the held estimate.")
    expect(panel.get_by_role("button", name="Approve $3,000")).to_be_visible()
    expect(page.get_by_text("SIU review due").first).to_be_visible()
    must = page.get_by_role("region", name="What must be true")
    expect(must).to_contain_text("Four estimates from one contractor match line by line, for roofs of different sizes.")
    look(page, size, "advance-while-the-repair-is-held", must, "Approve $3,000")

    open_case(page, url, STANDARD)
    expect(panel).to_contain_text("On hold")
    expect(panel).to_contain_text("The estimate this payment relies on is on hold until it ends.")
    expect(panel.get_by_role("button")).to_have_count(1)  # the link to the estimate, and nothing to decide
    for words in ("Comparison agent", "Policyholder assistant", "The repair estimate is on hold"):
        expect(history(page)).to_contain_text(words)
    look(page, size, "held-claim", history(page) if size == "desktop" else panel)
    if size == "phone":
        history(page).scroll_into_view_if_needed()
        history(page).screenshot(path=SHOTS / f"{size}-held-history.jpg", quality=82)


def test_the_investigator_reviews_confirms_and_the_adjuster_still_decides(page, world, size):
    url, claims, _, _ = world
    page.goto(url)
    switch_to(page, "SIU investigator")

    finding = page.get_by_role("region", name="Four estimates from one contractor match line by line")
    expect(finding).to_contain_text(REASON)
    expect(page.get_by_role("region", name="Linked claims").get_by_role("listitem")).to_have_count(4)
    lines = page.get_by_role("region", name="The estimates, line by line")
    expect(lines).to_contain_text("28 squares × $418 on all four")
    expect(lines).to_contain_text("2 loads × $675 on three, 2 loads × $660 for Caleb Vega")
    page.get_by_label("Add a note").fill("Called the number on the estimates: a recorded message, no business name.")
    page.get_by_role("button", name="Save note").click()
    expect(page.get_by_role("region", name="Your notes")).to_contain_text("Victor Lam")
    pictures_loaded(page)
    page.evaluate("window.scrollTo(0, 0)")
    look(page, size, "investigator", page.get_by_role("region", name="Your notes"), "Confirm the finding")

    page.get_by_label("Your finding, or why you’re clearing it").fill(FINDING)
    page.get_by_role("button", name="Confirm the finding").click()
    expect(page.get_by_role("region", name="Your outcome")).to_contain_text("Finding confirmed by Victor Lam")

    switch_to(page, "Supervisor")
    told = page.get_by_role("region", name="SIU reviews")
    expect(told).to_contain_text(FINDING)
    expect(told).not_to_contain_text("Called the number")
    look(page, size, "supervisor-finding", told)

    switch_to(page, "Desk adjuster")
    open_case(page, url, STANDARD)
    panel = page.locator(PANEL)
    expect(panel).to_contain_text("SIU finding confirmed")
    expect(panel.get_by_role("button", name=re.compile("^Approve"))).to_have_count(0)
    expect(panel.get_by_role("button", name="Change amount")).to_be_visible()
    expect(history(page)).to_contain_text("SIU ·")
    assert "Called the number" not in page.content()
    look(page, size, "after-the-finding", panel, "Change amount")
    panel.get_by_role("button", name="Change amount").click()
    panel.get_by_label("New amount").fill("9400")
    panel.get_by_label("Why are you changing it?").fill("A second estimate for the measured roof.")
    panel.get_by_role("button", name="Approve $9,400").click()
    expect(panel).to_contain_text("Nothing left to decide")
    assert [d["amount"] for d in claims.claim(STANDARD)["decisions"]] == [9400]


def test_an_overdue_review_reaches_the_supervisor(page, world, size):
    url, _, _, clock = world
    page.goto(url)
    switch_to(page, "Supervisor")
    told = page.get_by_role("region", name="SIU reviews")
    expect(told).to_contain_text("will appear here")

    clock.ahead = timedelta(days=5, minutes=1)
    page.reload()

    expect(told).to_contain_text("Escalated to you")
    expect(told).to_contain_text("Overdue")
    look(page, size, "supervisor-overdue", told)


def test_clearing_returns_the_claims_to_the_queue(page, world):
    url, _, _, _ = world
    page.goto(url)
    switch_to(page, "SIU investigator")
    page.get_by_label("Your finding, or why you’re clearing it").fill("The roofs were measured again and match.")
    page.get_by_role("button", name="Clear the review").click()
    expect(page.get_by_role("region", name="Your outcome")).to_contain_text("Cleared by Victor Lam")

    switch_to(page, "Desk adjuster")

    expect(page.get_by_text("20 cases are open")).not_to_contain_text("SIU review")
    expect(page.locator(f"main a[href='#{STANDARD}']")).to_contain_text("Repair: $10,381")
