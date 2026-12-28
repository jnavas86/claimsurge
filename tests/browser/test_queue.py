"""Walks the adjuster's queue (task 22) at desktop and phone size, and takes screenshots: the four counts, the days
left to pay or deny, and batch approval. No model is called: the evidence agent answers as it did in task 11's
benchmark, and the demo control's made-up notice days come with its answers.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_queue.py
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import re

import pytest
from playwright.sync_api import expect

from app import demo_answers
from tests.browser.test_decision_view import Benchmarked, run, stormed  # noqa: F401 (the fixtures)
from tests.browser.test_decisions import BLACK_BUTTONS, shot_down_to
from tests.browser.test_shell import DESIGN_PROBLEMS, browser, page, size  # noqa: F401 (the fixtures)
from tests.sample_answers import confirm, read_claim

MARISOL = "CS-2026-00417"  # answers on her own phone view, so her notice day is today
OWEN = "CS-2026-00435"
YILMAZ = "CS-2026-00450"  # a $3,000 advance, at the batch limit
DANA = {"x-claimsurge-person": "adjuster"}


@pytest.fixture
def queue(stormed):
    """The queue as the demo control leaves it, with Marisol Vega's own answer."""
    url, claims, store = stormed
    for case in store.cases():
        if demo_answers.to_play(case):
            run(read_claim(claims, store, Benchmarked(), case))
    confirm(claims, store, MARISOL)
    run(read_claim(claims, store, Benchmarked(), store.case(MARISOL)))
    return url, claims, store


def look(page, size, name, last, one_black=None):
    assert page.evaluate(BLACK_BUTTONS) == ([one_black] if one_black else [])
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot_down_to(page, size, name, last)


def counts(page) -> dict[str, int]:
    buttons = page.get_by_role("group", name="Show only").get_by_role("button")
    return {label: int(number) for number, label in (text.split(maxsplit=1) for text in buttons.all_inner_texts())}


def rows(page):
    return page.locator("main a[href^='#CS-']").filter(has_text=re.compile("Claim filed|imagery|Closed"))


def batch(page):
    return page.get_by_role("region", name="Approve together")


def test_the_counts_the_days_left_and_the_batch(page, queue, size):
    url, claims, _ = queue
    page.goto(url)
    expect(page.get_by_role("group", name="Show only")).to_be_visible()

    # The four numbers and the line under the title add up to every open case.
    shown = counts(page)
    assert list(shown) == ["Ready to decide", "Waiting on the policyholder", "Sent back", "Decided"]
    rest = 20 - sum(shown.values())
    expect(page.get_by_text("20 cases are open")).to_have_text(
        f"20 cases are open for Hurricane Calista. The numbers below cover {sum(shown.values())}; the other {rest} "
        "are claims that aren’t ready yet.")
    expect(page.get_by_text("Notice dates on simulated claims are made up")).to_be_visible()
    expect(page.get_by_role("link", name="Florida Statutes 627.70131(7)(a)")).to_have_attribute(
        "href", "https://m.flsenate.gov/statutes/627.70131")
    expect(page.get_by_text("Not modeled: up to 30 more days")).to_be_visible()
    # In the queue's order a claim near its 60th day comes before others as urgent: Caleb Abara's, second here.
    expect(rows(page).nth(1)).to_contain_text("6 days left")
    look(page, size, "queue", rows(page).nth(1))

    # Selecting a number shows only those claims, and selecting it again shows all.
    page.get_by_role("button", name="Ready to decide").click()
    expect(rows(page)).to_have_count(shown["Ready to decide"])
    expect(page.get_by_role("heading", name="Not ready yet")).to_have_count(0)
    page.get_by_role("button", name="Ready to decide").click()
    expect(rows(page)).to_have_count(20)
    page.get_by_role("button", name="Sent back").click()
    expect(page.get_by_text("Nothing has been sent back.")).to_be_visible()
    page.get_by_role("button", name="Sent back").click()

    # By days left, the fewest first, and the last 10 days marked.
    page.get_by_role("button", name="Days left").click()
    expect(rows(page).nth(0)).to_contain_text("6 days left")
    expect(rows(page).nth(0)).to_contain_text("Notice")
    expect(rows(page).nth(0)).to_contain_text("made up")
    expect(rows(page).nth(1)).to_contain_text("8 days left")
    expect(rows(page).nth(2)).to_contain_text("9 days left")
    look(page, size, "days-left", rows(page).nth(3))
    page.get_by_role("button", name="Queue order").click()

    # The batch is listed only once she opens it: five advances, each with its checks.
    expect(batch(page).get_by_role("button", name=re.compile("^Approve"))).to_have_count(0)
    batch(page).get_by_role("button", name="Review 5 advances").click()
    items = batch(page).get_by_role("list", name=re.compile("^Checks for"))
    expect(items).to_have_count(5)
    expect(items.first.get_by_role("listitem")).to_have_count(5)
    priya = batch(page).get_by_role("listitem").filter(has_text="Priya Holloway").first
    expect(priya).to_contain_text("Evidence incomplete for the repair, which is reviewed separately.")
    expect(priya).to_contain_text("No fraud review is open.")
    look(page, size, "batch", batch(page), "Approve 5 advances, $12,600")

    # One removed, and another opened: coming back, the batch is as she left it.
    batch(page).get_by_role("button", name="Remove Caleb Yilmaz from the batch").click()
    expect(batch(page).get_by_role("button", name="Add Caleb Yilmaz back to the batch")).to_be_focused()
    batch(page).get_by_role("link", name="Open Priya Holloway’s claim").click()
    expect(page.get_by_role("heading", level=1, name=re.compile("Priya|CS-2026-00436|1963"))).to_be_visible()
    page.go_back()
    expect(batch(page)).to_contain_text("Caleb Yilmaz is out of this batch.")

    batch(page).get_by_role("button", name="Approve 4 advances, $9,600").click()

    expect(batch(page).get_by_role("status")).to_have_text("4 advances approved as your decisions, $9,600 in all.")
    expect(batch(page).get_by_role("heading", name="Approve together")).to_be_focused()
    paid = {claim["claim_id"]: [p["amount"] for p in claim["payment_requests"]] for claim in claims.claims()}
    assert sum(len(amounts) for amounts in paid.values()) == 4 and paid[YILMAZ] == [] and paid[MARISOL] == [2400]
    assert {d["decided_by"] for claim in claims.claims() for d in claim["decisions"]} == {"Dana Whitfield"}
    look(page, size, "batch-approved", batch(page))


def test_a_batch_that_changed_since_it_was_shown_approves_nothing(page, queue):
    url, claims, _ = queue
    page.goto(url)
    batch(page).get_by_role("button", name="Review 5 advances").click()
    # Meanwhile Owen Whitlow's advance is approved on its own, as in another tab.
    reply = page.request.post(f"{url}/api/cases/{OWEN}/decisions", headers=DANA,
                              data={"kind": "advance", "action": "approve", "amount": 2400})
    assert reply.ok

    batch(page).get_by_role("button", name="Approve 5 advances, $12,600").click()

    expect(batch(page).get_by_role("alert")).to_have_text(
        f"Nothing was approved: {OWEN} changed since you saw the list. Check the list again.")
    expect(batch(page).get_by_role("button", name="Approve 4 advances, $10,200")).to_be_visible()
    assert [d["claim_id"] for claim in claims.claims() for d in claim["decisions"]] == [OWEN]
