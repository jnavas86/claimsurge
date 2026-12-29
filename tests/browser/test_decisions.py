"""Walks the adjuster's three actions (capability 6, criteria 2 to 5) and their results, at desktop and phone size,
and takes screenshots. The records reach the claims system's own screen. No model is called: the evidence agent
answers as it did in task 11's benchmark.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_decisions.py
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

from playwright.sync_api import expect

from tests.browser.test_decision_view import (  # noqa: F401 (the fixtures)
    PANEL, Benchmarked, open_case, run, stormed,
)
from tests.browser.test_shell import DESIGN_PROBLEMS, SHOTS, SIZES, browser, page, size  # noqa: F401 (the fixtures)
from tests.sample_answers import confirm, read_claim

MARISOL = "CS-2026-00417"  # unlivable: the advance is ready
OWEN = "CS-2026-00435"  # unlivable: the advance and the repair are both ready
STANDARD = "CS-2026-00446"  # a livable home with its repair ready
# The design: one black button at a time, besides the question box's round send button, which the approved design
# also shows black (docs/design/decision-view.png).
BLACK_BUTTONS = """() => [...document.querySelectorAll('button')]
    .filter(b => getComputedStyle(b).backgroundColor === 'rgb(17, 17, 20)' && b.offsetHeight)
    .filter(b => b.getAttribute('aria-label') !== 'Send')
    .map(b => b.textContent)"""


def checked(claims, store, case_id):
    """The policyholder confirms, and the claim is checked as the evidence agent did in the benchmark."""
    confirm(claims, store, case_id)
    run(read_claim(claims, store, Benchmarked(), store.case(case_id)))


def shot_down_to(page, size, name, last):
    """A screenshot from the top of the page to the bottom of `last`, as JPEG to keep the repository small."""
    page.mouse.move(0, 0)  # no hover effect in the picture
    page.evaluate("document.fonts.ready.then(() => window.scrollTo(0, 0))")
    end = last.bounding_box()
    clip = {"x": 0, "y": 0, "width": SIZES[size][0], "height": end["y"] + end["height"] + 24}
    page.screenshot(path=SHOTS / f"{size}-{name}.jpg", full_page=True, clip=clip, quality=82)


def look(page, size, name, last, one_black):
    """A screenshot of the decision, after checking the design's rules and that `one_black` is the one black
    button."""
    assert page.evaluate(BLACK_BUTTONS) == ([one_black] if one_black else [])
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot_down_to(page, size, name, last)


def history(page):
    return page.get_by_role("region", name="Claim history")


def test_approve(page, stormed, size):
    url, claims, store = stormed
    checked(claims, store, OWEN)
    open_case(page, url, OWEN)
    panel = page.locator(PANEL)
    expect(panel).to_contain_text("The repair payment of $8,147 is a separate decision.")
    expect(panel).to_contain_text("Rule: A home that can’t be lived in gets a living-expense advance")
    look(page, size, "approve-1-action", panel, "Approve $2,400")

    panel.get_by_role("button", name="Approve $2,400").click()

    expect(page.get_by_role("status").filter(has_text="You approved")).to_contain_text(
        "You approved the $2,400 living-expense advance. The payment is requested in the claims system.")
    expect(panel.get_by_role("heading", name="Repair payment")).to_be_focused()
    expect(panel).to_contain_text("$8,147")
    decided = history(page).get_by_role("listitem").filter(has_text="Approved the")
    expect(decided).to_contain_text("Approved the living-expense advance, $2,400.")
    expect(decided).to_contain_text("Dana Whitfield")
    expect(decided).to_contain_text("Adjuster ·")
    written = history(page).get_by_role("listitem").filter(has_text="Wrote the decision")
    expect(written).to_contain_text("Requested the $2,400 payment.")
    expect(written.get_by_role("link")).to_have_attribute("href", "/claims-system")
    # Her decision is the one row whose text stands out.
    expect(decided.get_by_text("Approved the")).to_have_css("color", "rgb(17, 17, 20)")
    expect(written.get_by_text("Wrote the decision")).to_have_css("color", "rgb(107, 111, 118)")
    assert [p["amount"] for p in claims.claim(OWEN)["payment_requests"]] == [2400]  # the advance alone
    look(page, size, "approve-2-result", history(page), "Approve $8,147")

    panel.get_by_role("button", name="Approve $8,147").click()
    expect(panel).to_contain_text("Nothing left to decide")
    expect(decided).to_have_count(2)
    assert [p["amount"] for p in claims.claim(OWEN)["payment_requests"]] == [2400, 8147]
    look(page, size, "approve-3-both-decided", history(page), None)


def test_change_the_amount(page, stormed, size):
    url, claims, store = stormed
    checked(claims, store, MARISOL)
    open_case(page, url, MARISOL)
    panel = page.locator(PANEL)

    panel.get_by_role("button", name="Change amount").click()
    expect(panel.get_by_label("New amount")).to_be_focused()
    panel.get_by_role("button", name="Cancel").click()
    expect(panel.get_by_role("button", name="Change amount")).to_be_focused()
    panel.get_by_role("button", name="Change amount").click()
    panel.get_by_label("New amount").fill("1800")
    panel.get_by_label("Why are you changing it?").fill("Ten days in a hotel, not fourteen.")
    expect(panel).to_contain_text("No more than $48,000, the policy’s cover for it.")
    look(page, size, "change-1-action", panel, "Approve $1,800")

    panel.get_by_role("button", name="Approve $1,800").click()

    expect(page.get_by_role("status").filter(has_text="You approved")).to_contain_text("You approved $1,800")
    expect(panel).to_contain_text("The repair is still open")
    expect(history(page)).to_contain_text("Changed the living-expense advance from $2,400 to $1,800 and approved it")
    expect(history(page)).to_contain_text("“Ten days in a hotel, not fourteen.”")
    assert claims.claim(MARISOL)["payment_requests"][0]["amount"] == 1800
    look(page, size, "change-2-result", history(page), None)


def test_send_back(page, stormed, size):
    url, claims, store = stormed
    checked(claims, store, STANDARD)
    open_case(page, url, STANDARD)
    panel = page.locator(PANEL)

    panel.get_by_role("button", name="Send back").click()
    reason = panel.get_by_label("What needs to happen before you decide?")
    expect(reason).to_be_focused()
    reason.fill("Ask the roofer why every slope needs new shingles.")
    look(page, size, "send-back-1-action", panel, "Send back")

    panel.get_by_role("button", name="Send back").click()

    expect(page.get_by_role("status").filter(has_text="You sent back")).to_contain_text("the repair payment")
    expect(panel).to_contain_text("Sent back by Dana Whitfield: “Ask the roofer why every slope needs new shingles.”")
    expect(history(page)).to_contain_text("Sent back the repair payment")
    assert claims.claim(STANDARD)["payment_requests"] == []
    look(page, size, "send-back-2-result", history(page), "Approve $10,381")


def test_a_refusal_is_explained_and_the_claim_read_again(page, stormed, size):
    url, claims, store = stormed
    checked(claims, store, MARISOL)
    open_case(page, url, MARISOL)
    # Someone approves it in another tab first.
    page.request.post(f"{url}/api/cases/{MARISOL}/decisions", headers={"x-claimsurge-person": "adjuster"},
                      data={"kind": "advance", "action": "approve", "amount": 2400})

    page.locator(PANEL).get_by_role("button", name="Approve $2,400").click()

    expect(page.get_by_role("alert")).to_have_text("That payment is already approved.")
    expect(history(page)).to_contain_text("Approved the living-expense advance, $2,400.")
    assert len(claims.claim(MARISOL)["payment_requests"]) == 1


def test_the_records_reach_the_claims_system_and_the_queue(page, stormed, size):
    url, claims, store = stormed
    for case_id in (OWEN, MARISOL, STANDARD):
        checked(claims, store, case_id)
    for case_id, body in [
        (OWEN, {"kind": "advance", "action": "approve", "amount": 2400}),
        (OWEN, {"kind": "repair", "action": "approve", "amount": 8147}),
        (MARISOL, {"kind": "advance", "action": "change", "amount": 1800, "reason": "Ten days, not fourteen."}),
        (STANDARD, {"kind": "repair", "action": "send_back", "reason": "Ask the roofer why every slope."}),
    ]:
        reply = page.request.post(f"{url}/api/cases/{case_id}/decisions", data=body,
                                  headers={"x-claimsurge-person": "adjuster"})
        assert reply.status == 204

    page.goto(f"{url}/claims-system")
    rows = page.get_by_role("listitem")
    owen = rows.filter(has_text=OWEN)
    for words in ("Owen Whitlow", "Payment requested", "Approved $2,400 by Dana Whitfield",
                  "for the living-expense advance", "Approved $8,147 by Dana Whitfield", "Documents: Policy record",
                  "Payment of $2,400 requested", "Payment of $8,147 requested"):
        expect(owen).to_contain_text(words)
    expect(rows.filter(has_text=MARISOL)).to_contain_text("Reason: Ten days, not fourteen.")
    expect(rows.filter(has_text=STANDARD)).to_contain_text("Sent back by Dana Whitfield")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot_down_to(page, size, "claims-system-records", rows.nth(2))

    page.goto(url)
    decided = page.get_by_role("region", name="Decided")
    expect(decided.get_by_role("listitem")).to_contain_text("Approved: living-expense advance $2,400 and repair $8,147")
    sent_back = page.get_by_role("region", name="Sent back")
    expect(sent_back.get_by_role("listitem")).to_contain_text("Sent back: Ask the roofer why every slope.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot_down_to(page, size, "queue-after", decided)
