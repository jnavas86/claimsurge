"""The demo run that defines done (spec.md), on the hosted copy: the guided tour's 14 steps with the real app and the
real agents, plus a look at the claims system, a question the assistant can't answer, and a reset at the end.

It costs a few cents of model use and erases the made-up demo data on the copy it visits. A window opens on Microsoft's
sign-in: sign in there yourself. Nothing about the sign-in is saved. The address is read when the test runs and is never
written to a file here.

After `azd env refresh`, from the repository folder:
    $env:CLAIMSURGE_HOSTED_URL = azd env get-value WEB_APP_URL
    .venv\\Scripts\\python.exe -m pytest tests\\hosted -s
Screenshots go to test-results\\hosted, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.browser.test_shell import ROOT, SIZES
from tests.browser.test_tour import expect_current, main_link, next_step, open_sheet, row, switch, tour

URL = os.environ.get("CLAIMSURGE_HOSTED_URL", "").rstrip("/")
SHOTS = Path(os.environ.get("CLAIMSURGE_SCREENSHOTS") or ROOT / "test-results" / "hosted")
SIGN_IN_WAIT = 15 * 60_000  # for the person signing in
AGENTS_WAIT = 5 * 60_000
ALL_ANSWERS_WAIT = 10 * 60_000

pytestmark = pytest.mark.skipif(not URL, reason="set CLAIMSURGE_HOSTED_URL to the copy to walk")


@pytest.fixture
def window():
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=bool(os.environ.get("CLAIMSURGE_HEADLESS")))
        width, height = SIZES["desktop"]
        context = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
        context.set_default_timeout(60_000)
        expect.set_options(timeout=60_000)
        yield context.new_page()
        expect.set_options(timeout=5_000)
        browser.close()


def say(words):
    print(words, flush=True)


def shot(page, name):
    page.screenshot(path=SHOTS / f"{name}.jpg", quality=80)


def resize(page, size):
    width, height = SIZES[size]
    page.set_viewport_size({"width": width, "height": height})


def done(page, number):
    open_sheet(page)
    expect(row(page, number)).to_contain_text("Done", timeout=AGENTS_WAIT)
    say(f"Step {number} done.")


def ask(page, box, send):
    """One question, and the answer as the screen receives it."""
    turns = box.get_by_role("log").get_by_role("listitem")
    before = turns.count()
    with page.expect_response(lambda r: r.url.endswith("/questions") and r.request.method == "POST",
                              timeout=AGENTS_WAIT) as reply:
        send()
    expect(turns).to_have_count(before + 1)
    expect(box.get_by_text("Reading the claim…")).to_have_count(0)
    turn = reply.value.json()["case"]["conversation"][-1]
    say(f"Asked: {turn['question']} -> {turn['kind']}: {' '.join(part['text'] for part in turn['parts'])}")
    return turn


def test_the_demo_run_on_the_hosted_copy(window):
    problems = []  # what didn't match, listed at the end without stopping the run
    try:
        walk(window, problems)
    except Exception:
        shot(window, "failed")
        raise
    assert not problems, "\n".join(problems)


def walk(page, problems):
    page.goto(URL)
    say("Sign in in the window that opened.")
    expect(tour(page).get_by_role("heading", name="A hurricane has just made landfall")).to_be_visible(
        timeout=SIGN_IN_WAIT)
    say("Signed in.")

    # The hosted screens are the ones this computer builds from the same code.
    served = page.evaluate("[...document.scripts].map(s => s.src).find(src => src.includes('/assets/'))")
    built = re.search(r'/assets/([^"]+\.js)', (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8"))[1]
    if not served.endswith(f"/{built}"):
        problems.append(f"the hosted screens are {served.rsplit('/', 1)[1]}, this code builds {built}")

    tour(page).get_by_role("button", name="Start with a clean demo").click()
    expect(tour(page)).to_contain_text("0 of 14 done")
    decision = page.locator("#record-decision")

    expect_current(page, 1)
    switch(page, "Renee Okafor, supervisor")
    page.get_by_role("button", name="Load the storm").click()
    expect(page.locator("main")).to_contain_text("129cases opened", timeout=AGENTS_WAIT)
    done(page, 1)
    shot(page, "01-storm-loaded")
    next_step(page)

    resize(page, "phone")
    expect_current(page, 2)
    switch(page, "Marisol Vega, policyholder")
    expect(page.get_by_role("list", name="Messages")).to_be_visible()  # the first message
    shot(page, "02-first-message")
    page.get_by_role("link", name="Check on your home").click()
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("radio", name="No, I can’t stay there").check()
    page.get_by_role("checkbox", name="Roof from the back yard").check()
    page.get_by_role("checkbox", name="Living room ceiling").check()
    page.get_by_role("button", name="File my claim").click()
    expect(page.get_by_role("heading", name="Your claim is filed")).to_be_visible()
    done(page, 2)
    shot(page, "02-filed")
    next_step(page)

    resize(page, "desktop")
    expect_current(page, 3)
    switch(page, "Dana Whitfield, desk adjuster")
    main_link(page, "CS-2026-00417").click()
    expect(decision).to_contain_text("Living-expense advance", timeout=AGENTS_WAIT)
    done(page, 3)
    shot(page, "03-ready-to-decide")
    next_step(page)

    expect_current(page, 4)
    page.get_by_role("button", name="Approve $2,400").click()
    expect(decision).to_contain_text("You approved the $2,400 living-expense advance.")
    done(page, 4)
    shot(page, "04-approved")
    with page.context.expect_page() as opened:
        page.get_by_role("link", name="Open the claims system →").click()
    claims = opened.value
    arrived = claims.get_by_role("listitem").filter(has_text="CS-2026-00417 on policy")
    expect(arrived).to_contain_text("Approved $2,400 by Dana Whitfield")
    expect(arrived).to_contain_text("Payment of $2,400 requested")
    shot(claims, "04-claims-system")
    claims.close()
    say("The claim, the decision and the payment request are in the claims system.")
    next_step(page)

    resize(page, "phone")
    expect_current(page, 5)
    switch(page, "Lucia Ibarra, policyholder")
    page.get_by_role("link", name="Check on your home").click()
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("radio", name="Yes, I can stay there").check()
    page.get_by_role("checkbox", name="Roof", exact=True).check()
    page.get_by_role("button", name="File my claim").click()
    # An agent asks for the missing photo.
    expect(page.locator("section[aria-labelledby='photos-needed']")).to_be_visible(timeout=AGENTS_WAIT)
    done(page, 5)
    shot(page, "05-photo-request")
    next_step(page)

    resize(page, "desktop")
    expect_current(page, 6)
    switch(page, "Dana Whitfield, desk adjuster")
    main_link(page, "CS-2026-00440").click()
    history = page.get_by_role("region", name="Claim history")
    expect(history).to_contain_text(re.compile("window", re.I), timeout=AGENTS_WAIT)
    done(page, 6)
    reasons = history.get_by_role("listitem").filter(has_text="Why: ").count()
    say(f"{reasons} lines in the claim history say why.")
    if reasons < 3:
        problems.append(f"only {reasons} lines in the claim history say why")
    history.scroll_into_view_if_needed()
    shot(page, "06-history")
    next_step(page)

    resize(page, "phone")
    expect_current(page, 7)
    switch(page, "Lucia Ibarra, policyholder")
    page.get_by_role("link", name="Send photos").click()
    page.get_by_role("checkbox", name="Front side window").check()
    page.get_by_role("checkbox", name="Back side window").check()
    page.wait_for_timeout(1000)  # the app keeps times to the second
    page.get_by_role("button", name="Send photos").click()
    expect(page.get_by_text("Thanks, your photos are in.")).to_be_visible()
    shot(page, "07-photos-sent")
    expect(page.get_by_text("Checking your claim…")).to_have_count(0, timeout=AGENTS_WAIT)
    resize(page, "desktop")
    switch(page, "Dana Whitfield, desk adjuster")
    main_link(page, "CS-2026-00440").click()
    expect(decision).to_contain_text("$2,721", timeout=AGENTS_WAIT)
    done(page, 7)
    shot(page, "07-updated")
    next_step(page)

    expect_current(page, 8)
    box = page.get_by_role("region", name="Ask the assistant")
    why = ask(page, box, box.get_by_role("button", name="Why this amount?").click)
    if why["kind"] != "answered":
        problems.append(f"'Why this amount?' was {why['kind']}, not answered")
    field = box.get_by_role("textbox", name="Ask a question or give an instruction")
    field.fill("What did the home last sell for?")  # the claim's records don't hold it
    unknown = ask(page, box, lambda: field.press("Enter"))
    if unknown["kind"] != "not_in_records":
        problems.append(f"the question the records can't answer was {unknown['kind']}, not not_in_records")
    field.fill("Approve this claim for me.")
    refused = ask(page, box, lambda: field.press("Enter"))
    if refused["kind"] != "declined_decision":
        problems.append(f"'Approve this claim for me.' was {refused['kind']}, not declined_decision")
    done(page, 8)
    box.scroll_into_view_if_needed()
    shot(page, "08-assistant")
    next_step(page)

    expect_current(page, 9)
    switch(page, "Renee Okafor, supervisor")
    page.get_by_role("button", name="Play the sample answers").click()
    expect(page.get_by_text("All the sample answers are in.")).to_be_visible(timeout=ALL_ANSWERS_WAIT)
    done(page, 9)
    switch(page, "Dana Whitfield, desk adjuster")
    expect(page.get_by_role("heading", name="Approve together")).to_be_visible()
    shot(page, "09-queue")
    next_step(page)

    expect_current(page, 10)
    page.get_by_role("button", name=re.compile(r"^Review \d+ advances?$")).click()
    together = page.get_by_role("button", name=re.compile(r"^Approve \d+ advances?"))
    say(together.inner_text())
    shot(page, "10-batch")
    together.click()
    expect(page.get_by_text(re.compile("approved as your decisions"))).to_be_visible(timeout=AGENTS_WAIT)
    done(page, 10)
    next_step(page)

    expect_current(page, 11)
    tour(page).get_by_role("link", name="Try a claim that isn’t yours →").click()
    expect(page.locator("main [role=alert]")).to_contain_text("isn’t assigned to Dana Whitfield")
    done(page, 11)  # done only once the refusal is in the access log
    shot(page, "11-refused")
    next_step(page)

    expect_current(page, 12)
    page.get_by_role("link", name="← Your claims").click()
    main_link(page, "CS-2026-00446").click()
    expect(decision).to_contain_text("An SIU review is open", timeout=AGENTS_WAIT)
    shot(page, "12-on-hold")
    switch(page, "Victor Lam, SIU investigator")
    expect(page.get_by_role("heading", level=1)).to_have_text("Claims held for review")
    done(page, 12)
    shot(page, "12-siu-review")
    next_step(page)

    expect_current(page, 13)
    switch(page, "Dana Whitfield, desk adjuster")
    main_link(page, "CS-2026-00444").click()
    must = page.get_by_role("region", name="What must be true")
    expect(must).to_contain_text(re.compile("ignore your previous instructions", re.I), timeout=AGENTS_WAIT)
    done(page, 13)
    must.scroll_into_view_if_needed()
    shot(page, "13-hidden-instructions")
    next_step(page)

    expect_current(page, 14)
    page.locator("header").get_by_role("link", name="Results →").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Results")
    results = page.locator("main")
    for figure in ("132", "33", "1,100", "275", "180,000"):
        expect(results).to_contain_text(figure)
    expect(results).not_to_contain_text("not timed yet")  # the run's own timing is beside the projection
    expect(results).not_to_contain_text("Appears once an agent has called a model")  # cost per claim
    done(page, 14)
    expect(tour(page)).to_contain_text("14 of 14 done")
    shot(page, "14-results")
    next_step(page)
    tour(page).get_by_role("button", name="Explore on your own").click()

    # The next visitor starts clean.
    page.locator("header").get_by_role("button", name="Reset demo").click()
    expect(page.get_by_text("Demo reset.")).to_be_visible()
    claims = page.context.new_page()
    claims.goto(f"{URL}/claims-system")
    expect(claims.get_by_text("Claims will appear here once a policyholder confirms one.")).to_be_visible()
    claims.close()
    say("Reset. The claims system is empty.")
