"""Walks the results view (capability 10) at desktop and phone size, and takes screenshots. The new path's timing is
the screen's own: where a check needs time to pass, it moves the browser's clock. No model is called: the evidence
agent answers as it did in task 11's benchmark, with the tokens those runs took.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_results.py
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import json
import re
from pathlib import Path

from playwright.sync_api import expect

from app import demo_answers
from tests.browser.test_decision_view import PANEL, Benchmarked, open_case, run, shot, stormed  # noqa: F401
from tests.browser.test_decisions import MARISOL, OWEN, STANDARD, checked
from tests.browser.test_shell import DESIGN_PROBLEMS, browser, page, size  # noqa: F401 (the fixtures)
from tests.sample_answers import read_claim

IMAGE_TEST = Path(__file__).parents[2] / "app" / "image_test.json"


def check_all(claims, store):
    """The other sample policyholders answer, as with the demo control, and the evidence agent reads each claim, so the
    log holds what those reads cost."""
    for case in demo_answers.pending(store):
        run(read_claim(claims, store, Benchmarked(), case))


def open_results(page):
    page.get_by_role("link", name="Results →").click()
    expect(page.get_by_role("heading", level=1, name="Results")).to_be_visible()
    expect(page.get_by_role("heading", name="Image test")).to_be_visible()


def minutes_panel(page):
    return page.get_by_role("region", name="Adjuster minutes per claim")


def row(page, text):
    return page.get_by_role("row").filter(has_text=text)


def approve(page, amount):
    page.locator(PANEL).get_by_role("button", name=f"Approve ${amount}").click()
    expect(page.get_by_role("status").filter(has_text="You approved")).to_be_visible()


def test_before_anything_is_timed(page, stormed, size):
    url, claims, store = stormed
    check_all(claims, store)
    page.goto(url)
    open_results(page)

    panel = minutes_panel(page)
    for words in ("132", "Assumption. Range 75 to 215.", "33", "Projection, not measured.",
                  "Timed in this demo: not timed yet.", "99 minutes less per claim with ClaimSurge, projected.",
                  "Today’s minutes and ClaimSurge’s are both assumptions, so this isn’t a measured saving.",
                  "If today’s path were 25% faster than assumed (99 minutes): 66 minutes less.",
                  "Field inspections and contractors’ work come on top"):
        expect(panel).to_contain_text(words)
    for words in ("1,100", "Range 625 to 1,792", "275"):
        expect(row(page, "Desk adjusters needed")).to_contain_text(words)
    for words in ("an example", "66", "Range 37.5 to 107.5", "16.5"):
        expect(row(page, "Days to decide them all")).to_contain_text(words)
    model_cost = row(page, "Model cost for all of them")
    for words in ("estimated for production", "None", "About $5,300", "An estimate, about 3 cents a claim"):
        expect(model_cost).to_contain_text(words)
    expect(model_cost.get_by_role("link", name="Production estimate →")).to_have_attribute(
        "href", re.compile(r"docs/architecture/production\.md$"))
    expect(page.get_by_label("Model cost a claim in production (cents)")).to_have_value("2.92")
    cost = page.get_by_role("region", name="Model cost per claim")
    expect(cost).to_contain_text("Read from the agents’ log")
    expect(cost).to_contain_text("about 30 pieces of agent work a claim, about 3 cents.")
    expect(cost.get_by_role("link", name="Production estimate →")).to_have_attribute(
        "href", re.compile(r"docs/architecture/production\.md$"))
    expect(page.get_by_label("Desk adjusters on the storm")).to_have_accessible_description(
        "Example, set your own, no source.")
    image = page.get_by_role("region", name="Image test")
    test = json.loads(IMAGE_TEST.read_text(encoding="utf-8"))  # the latest scoring runs, counted
    expect(image).to_contain_text(f"{test['matched']} of {test['readings']}")
    for miss in test["misses"]:
        expect(image).to_contain_text(f"{miss['claim_id']}: made {miss['planted']}, read as {miss['read']}, "
                                      f"in reading {miss['run']} of {test['runs']}.")
    expect(page.get_by_text("Not timed yet. Claims decided as the desk adjuster")).to_be_visible()
    expect(page.get_by_text("A changed amount or a send-back will appear here")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "results-not-timed")


def test_the_projection_follows_the_assumptions(page, stormed, size):
    url, _, _ = stormed
    page.goto(f"{url}/#results")
    needed = row(page, "Desk adjusters needed")
    expect(needed).to_contain_text("275")

    page.get_by_label("Review evidence and sources").fill("18")
    expect(minutes_panel(page)).to_contain_text("43")
    expect(needed).to_contain_text("359")
    page.get_by_label("Claims from the storm").fill("90000")
    expect(page.get_by_role("heading", name="At 90,000 claims")).to_be_visible()
    expect(needed).to_contain_text("550")
    model_cost = row(page, "Model cost for all of them")
    expect(model_cost).to_contain_text("About $2,600")
    page.get_by_label("Model cost a claim in production (cents)").fill("5")
    expect(model_cost).to_contain_text("About $4,500")
    expect(model_cost).to_contain_text("about 5 cents a claim")
    page.get_by_label("Desk adjusters on the storm").fill("")
    expect(row(page, "Days to decide them all")).to_contain_text("—")
    expect(page.get_by_text("Enter a number.")).to_be_visible()

    page.get_by_role("button", name="Use the starting assumptions again").click()

    expect(page.get_by_role("heading", name="At 180,000 claims")).to_be_visible()
    expect(needed).to_contain_text("1,100")
    expect(needed).to_contain_text("275")
    expect(model_cost).to_contain_text("About $5,300")


def test_only_time_on_the_claim_counts(page, stormed, size):
    url, claims, store = stormed
    checked(claims, store, OWEN)  # an advance and a repair to decide
    page.clock.install()
    open_case(page, url, OWEN)

    page.clock.fast_forward("00:45")  # reading
    page.mouse.move(10, 10)
    page.clock.fast_forward("10:00")  # walked away: counts as 2 minutes
    page.mouse.move(20, 20)
    hide(page, True)
    page.clock.fast_forward("30:00")  # another tab: doesn't count
    hide(page, False)
    page.get_by_role("link", name="← Your claims").click()
    expect(page.get_by_role("heading", level=1, name="Your claims")).to_be_visible()
    page.clock.fast_forward("01:00:00")  # back at the queue: doesn't count
    open_case(page, url, OWEN)
    approve(page, "2,400")
    approve(page, "8,147")

    seconds = store.result(OWEN, f"time-{OWEN}")["seconds"]
    assert 165 <= seconds < 180, seconds  # 45 seconds, 2 minutes, and the clicks
    open_results(page)
    expect(minutes_panel(page)).to_contain_text(re.compile(
        r"Timed in this demo: 2\.[89] minutes a claim on 1 claim, by whoever played the adjuster on made-up claims\. "
        r"A real review takes longer\."))
    expect(minutes_panel(page)).to_contain_text("33")  # the projection keeps its own minutes
    timed = page.get_by_role("region", name="Timed in this demo")
    expect(timed.get_by_role("listitem")).to_contain_text("Counted")
    expect(timed.get_by_role("link", name=OWEN)).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []


def hide(page, hidden):
    """As a browser does when the tab goes out of sight, or comes back."""
    page.evaluate(
        """hidden => {
            Object.defineProperty(document, 'hidden', { value: hidden, configurable: true });
            document.dispatchEvent(new Event('visibilitychange'));
        }""",
        hidden,
    )


def test_decisions_reach_the_results_with_their_time(page, stormed, size):
    url, claims, store = stormed
    check_all(claims, store)
    checked(claims, store, MARISOL)
    open_case(page, url, MARISOL)
    panel = page.locator(PANEL)
    panel.get_by_role("button", name="Change amount").click()
    panel.get_by_label("New amount").fill("1800")
    panel.get_by_label("Why are you changing it?").fill("Ten days in a hotel, not fourteen.")
    panel.get_by_role("button", name="Approve $1,800").click()
    expect(panel).to_contain_text("The repair is still open")
    open_case(page, url, STANDARD)
    panel.get_by_role("button", name="Send back").click()
    panel.get_by_label("What needs to happen before you decide?").fill("Ask why every slope needs new shingles.")
    panel.get_by_role("button", name="Send back").click()
    expect(page.get_by_role("status").filter(has_text="You sent back")).to_be_visible()

    open_results(page)  # robot speed: the time is real, and short

    expect(minutes_panel(page)).to_contain_text(re.compile(r"Timed in this demo: .+ a claim on 2 claims,"))
    timed = page.get_by_role("region", name="Timed in this demo").get_by_role("listitem")
    expect(timed).to_have_count(2)
    cases = page.get_by_role("region", name="Kept as test cases").get_by_role("listitem")
    expect(cases.first).to_contain_text("Living-expense advance, recommended $2,400, approved $1,800.")
    expect(cases.first).to_contain_text("Changed the amount")
    expect(cases.last).to_contain_text("Repair payment, recommended $10,381.")
    expect(cases.last).to_contain_text("“Ask why every slope needs new shingles.”")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "results-timed")
