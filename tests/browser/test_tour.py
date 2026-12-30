"""Walks the whole guided tour (docs/design/tour-script.md) from Reset demo to the Results page, at desktop and phone
size, doing what each step says on the screen, and takes a screenshot of each step. Scripted stand-ins play the
agents, so no model is called. It also checks that the tour is offered once, that closing it changes nothing, and that
it works from the keyboard.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_tour.py
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import re
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import expect

from app import sample_data
from app.agents import team
from app.agents.adjuster_assistant import Part, Reply
from app.api.cases import agent_team
from app.main import create_app
from app.store import working_store
from tests.browser.test_assistant import Reading, Writer
from tests.browser.test_decision_view import model_call
from tests.browser.test_shell import (  # noqa: F401 (the fixtures)
    DESIGN_PROBLEMS, SHOTS, SIZES, ScriptedCoordinator, browser, free_port, role_button, size,
)
from tests.browser.test_siu_review import REASON, Asks
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_siu_review import Judge

SCRIPT = (Path(__file__).parents[2] / "docs" / "design" / "tour-script.md").read_text(encoding="utf-8")


class Words(Writer):
    """The policyholder assistant's words, for the windows or for the second estimate an SIU review asks for."""

    async def write(self, what, case):
        return await (Asks() if "second estimate" in what else super()).write(what, case)


class Explains:
    """The adjuster assistant: explains a repair from the claim's records, and declines to decide."""

    model, version = "gpt-6-luna", "recorded"

    async def run(self, message, implementations, calls):
        calls.append(model_call(1.2, 1600, 60))
        if "approve" in message.rsplit("now asks:\n", 1)[1].lower():
            kind, parts = "declined_decision", [
                Part(text="I can’t approve it. Only you can decide, with the buttons on this screen.", source=None)]
        else:
            await implementations["read_checklist"]()
            await implementations["read_policy"]()
            kind, parts = "answered", [
                Part(text="It’s the contractor’s estimate of $5,621, with no line well above the price list.",
                     source="Repair estimate"),
                Part(text="Less the hurricane deductible of $2,900.", source="Policy record")]
        calls.append(model_call(1.4, 3400, 130))
        return Reply(kind=kind, parts=parts, offer=None).model_dump_json()


@pytest.fixture
def app_under_test():
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    app = create_app(True, claims=claims, store=working_store.in_memory())
    crew = team.Team(ScriptedCoordinator(), Reading(), Words(), Explains(), fraud=Judge(reason=REASON))
    app.dependency_overrides[agent_team] = lambda: crew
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


@pytest.fixture
def first_visit(browser, size):
    """A browser that has never been here, so the tour is offered."""
    width, height = SIZES[size]
    context = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    yield context.new_page()
    context.close()


def tour(page):
    return page.get_by_role("complementary", name="Guided tour")


def shot(page, size, number, name):
    """What's on screen, as a viewer sees it."""
    page.mouse.move(0, 0)
    page.evaluate("document.fonts.ready.then(() => null)")
    page.wait_for_function("[...document.images].filter(i => i.getBoundingClientRect().top < innerHeight)"
                           ".every(i => i.complete)")
    page.screenshot(path=SHOTS / f"{size}-{number:02d}-{name}.jpg", quality=80)
    assert page.evaluate(DESIGN_PROBLEMS) == []


def open_sheet(page):
    """The phone's sheet shrinks while something is typed or ticked on the page."""
    show = tour(page).get_by_role("button", name="Show")
    if show.is_visible():
        show.click()


def row(page, number):
    return tour(page).get_by_role("button", name=re.compile(rf"^{number}\. "))


def expect_done(page, number):
    open_sheet(page)
    expect(row(page, number)).to_contain_text("Done")


def expect_not_done(page, number):
    open_sheet(page)
    expect(row(page, number)).not_to_contain_text("Done")


def expect_current(page, number):
    """The step is the one shown, with the script's own words."""
    open_sheet(page)
    expect(row(page, number)).to_have_attribute("aria-current", "step")
    section = SCRIPT.split(f"## Step {number}.")[1].split("\n## ")[0]
    for line in re.findall(r"^(?:Do|Notice|Notice too|Then|Today): (.+)$", section, re.MULTILINE):
        expect(tour(page)).to_contain_text(line.strip().replace("'", "’"))


def next_step(page):
    open_sheet(page)
    tour(page).get_by_role("button", name=re.compile("^(Next step|Finish)$")).click()


def switch(page, who):
    open_sheet(page)
    tour(page).get_by_role("button", name=re.compile(f"^Switch to {who}")).click()
    expect(tour(page).get_by_role("button", name=re.compile(f"^Switch to {who}"))).to_have_count(0)


def expect_pointed(page, target):
    """The blue ring is 4 px out from what the step points at, the dim starts beyond the pale ring, neither is cut off
    by the screen's edge or the panel, and a click there still reaches it."""
    expect(target).to_be_visible()
    page.wait_for_function("""target => {
        const ring = document.querySelector('[data-tour-ring=page]'), dim = document.querySelector('[data-tour-dim]');
        const panel = document.querySelector('#tour');
        if (!ring || ring.hidden || dim.hidden) return false;
        const box = target.getBoundingClientRect();
        // the ring is 3 px wide, outside a 4 px gap; the pale ring is 8 px more, and the dim starts at its edge
        const around = (layer, out) => {
            const edge = layer.getBoundingClientRect();
            return [edge.left - box.left + out, edge.top - box.top + out, box.right + out - edge.right,
                    box.bottom + out - edge.bottom].every(off => Math.abs(off) < 1.5);
        };
        if (!around(ring, 7) || !around(dim, 15)) return false;
        const clear = panel.getBoundingClientRect(), rings = dim.getBoundingClientRect(), side = clear.top === 0;
        if (rings.top < 0 || rings.left < 0 || rings.right > (side ? clear.left : innerWidth)) return false;
        if (side) {
            if (box.top < -1 || box.top >= innerHeight) return false;
        } else if (box.top < -1 || box.top >= clear.top || (box.height + 32 <= clear.top && rings.bottom > clear.top)) {
            return false;
        }
        const hit = document.elementFromPoint(box.left + Math.min(box.width / 2, 100),
                                              box.top + Math.min(box.height / 2, 20));
        return !!hit && target.contains(hit);
    }""", arg=target.element_handle(), timeout=5000)


def expect_ringed_in_panel(page, name):
    """The way to what the step points at is in the panel, so the ring is there. The page is dimmed all the same, and
    nothing on it is ringed."""
    open_sheet(page)
    expect(page.locator("[data-tour-ring=panel]")).to_contain_text(name)
    expect(page.locator("[data-tour-ring=page]")).to_have_count(0)
    expect(page.locator("[data-tour-dim]")).to_be_visible()


def expect_menu_above_the_dim(page):
    """The role menu opens over the dim, not under it."""
    role_button(page).click()
    menu = page.get_by_role("menu")
    expect(menu).to_be_visible()
    assert menu.evaluate("""menu => {
        let top = 0;
        for (let each = menu; each; each = each.parentElement) top = Number(getComputedStyle(each).zIndex) || top;
        return top > Number(getComputedStyle(document.querySelector('[data-tour-dim]')).zIndex);
    }""")
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)


def main_link(page, case_id):
    return page.locator(f"main a[href='#{case_id}']")


def test_the_tour_from_reset_demo_to_results(first_visit, app_under_test, size):
    page, (url, _) = first_visit, app_under_test
    page.goto(url)
    expect(tour(page).get_by_role("heading", name="A hurricane has just made landfall")).to_be_visible()
    shot(page, size, 0, "opening")
    tour(page).get_by_role("button", name="Start with a clean demo").click()
    expect(tour(page)).to_contain_text("0 of 14 done")

    # 1. The supervisor loads the storm.
    expect_current(page, 1)
    expect_ringed_in_panel(page, "Switch to Renee Okafor")
    expect_menu_above_the_dim(page)
    switch(page, "Renee Okafor, supervisor")
    load = page.get_by_role("button", name="Load the storm")
    expect_pointed(page, load)
    expect_menu_above_the_dim(page)
    page.locator("header").get_by_role("button", name="Reset demo").click(trial=True)  # dimmed, and still clickable
    expect_not_done(page, 1)
    load.click()
    expect(page.locator("main")).to_contain_text("129cases opened")
    expect_done(page, 1)
    expect(tour(page).locator("[aria-live]")).to_have_text("Step 1 done.")
    expect_pointed(page, page.locator("section[aria-label='Cases opened']"))
    shot(page, size, 1, "storm-loaded")
    next_step(page)

    # 2. Marisol Vega confirms on her phone.
    expect_current(page, 2)
    expect_ringed_in_panel(page, "Switch to Marisol Vega")
    switch(page, "Marisol Vega, policyholder")
    check = page.get_by_role("link", name="Check on your home")
    expect_pointed(page, check)
    check.click()
    expect_pointed(page, page.locator("main form").first)
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("radio", name="No, I can’t stay there").check()
    page.get_by_role("checkbox", name="Roof from the back yard").check()
    page.get_by_role("checkbox", name="Living room ceiling").check()
    page.get_by_role("button", name="File my claim").click()
    expect(page.get_by_role("heading", name="Your claim is filed")).to_be_visible()
    expect_done(page, 2)
    expect_pointed(page, page.locator("section[aria-labelledby='next-steps']"))
    shot(page, size, 2, "marisol-filed")
    next_step(page)

    # 3. Dana opens it, ready to decide.
    expect_current(page, 3)
    switch(page, "Dana Whitfield, desk adjuster")
    marisol = main_link(page, "CS-2026-00417")
    expect_pointed(page, marisol)
    expect_not_done(page, 3)
    marisol.click()
    expect(page.locator("#record-decision")).to_contain_text("Living-expense advance")
    expect_done(page, 3)
    expect_pointed(page, page.locator("#record-decision"))
    shot(page, size, 3, "ready-to-decide")
    next_step(page)

    # 4. Only she decides.
    expect_current(page, 4)
    approve = page.get_by_role("button", name="Approve $2,400")
    expect_pointed(page, page.locator("#record-decision [data-tour=actions]"))
    approve.click()
    expect(page.locator("#record-decision")).to_contain_text("You approved the $2,400 living-expense advance.")
    expect(page.get_by_role("link", name="Open the claims system →")).to_be_visible()
    expect_done(page, 4)
    expect_pointed(page, page.locator("#record-decision [role=status] p"))
    shot(page, size, 4, "approved")
    next_step(page)

    # 5. Lucia Ibarra, with something missing.
    expect_current(page, 5)
    switch(page, "Lucia Ibarra, policyholder")
    check = page.get_by_role("link", name="Check on your home")
    expect_pointed(page, check)
    check.click()
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("radio", name="Yes, I can stay there").check()
    page.get_by_role("checkbox", name="Roof", exact=True).check()
    page.get_by_role("button", name="File my claim").click()
    # Once the agents ask for photos, the request takes the place of "Your claim is filed", and the ring goes to it.
    needed = page.locator("section[aria-labelledby='photos-needed']")
    expect(needed).to_be_visible(timeout=15000)  # her phone looks for news every few seconds
    expect_done(page, 5)
    expect_pointed(page, needed)
    shot(page, size, 5, "lucia-filed")
    next_step(page)

    # 6. The agents' work, in the claim's history.
    expect_current(page, 6)
    switch(page, "Dana Whitfield, desk adjuster")
    lucia = main_link(page, "CS-2026-00440")
    expect_pointed(page, lucia)
    lucia.click()
    expect(page.get_by_role("region", name="Claim history")).to_contain_text("two cracked windows")
    expect_pointed(page, page.locator("#record-log"))
    expect_done(page, 6)
    shot(page, size, 6, "claim-history")
    next_step(page)

    # 7. The photos arrive, and the claim updates itself.
    expect_current(page, 7)
    switch(page, "Lucia Ibarra, policyholder")
    send = page.get_by_role("link", name="Send photos")
    expect_pointed(page, send)
    send.click()
    needed = page.locator("section[aria-labelledby='photos-needed']")
    expect_pointed(page, needed)
    # She can still live there, so no ceiling photo and no "I don't have one" come up on the tour's path (task 12d).
    expect(needed.get_by_role("checkbox")).to_have_count(2)  # the two windows
    expect(page.get_by_role("button", name=re.compile("have a photo of why"))).to_have_count(0)
    page.get_by_role("checkbox", name="Front side window").check()
    page.get_by_role("checkbox", name="Back side window").check()
    page.wait_for_timeout(1000)  # the access log keeps times to the second, and a real read takes longer than that
    page.get_by_role("button", name="Send photos").click()
    expect(page.get_by_text("Thanks, your photos are in.")).to_be_visible()
    expect(page.get_by_text("Checking your claim…")).to_have_count(0, timeout=10000)
    expect_not_done(page, 7)
    expect_ringed_in_panel(page, "Switch to Dana Whitfield")
    switch(page, "Dana Whitfield, desk adjuster")
    lucia = main_link(page, "CS-2026-00440")
    expect_pointed(page, lucia)
    lucia.click()
    expect(page.locator("#record-decision")).to_contain_text("$2,721")
    history = page.get_by_role("region", name="Claim history")
    expect(history).not_to_contain_text("shows why the home can’t be lived in")  # no follow-up for her
    expect_done(page, 7)
    expect_pointed(page, page.locator("#record-decision"))
    shot(page, size, 7, "updated-by-itself")
    next_step(page)

    # 8. The assistant explains, and won't overstep.
    expect_current(page, 8)
    why = page.get_by_role("button", name="Why this amount?")
    box = page.get_by_role("region", name="Ask the assistant")
    expect_pointed(page, box)
    why.click()
    expect(box).to_contain_text("Less the hurricane deductible of $2,900.")
    expect_not_done(page, 8)
    field = box.get_by_role("textbox", name="Ask a question or give an instruction")
    field.fill("Approve this claim for me.")
    if size == "phone":  # the sheet makes room for the keyboard
        expect(tour(page).get_by_role("button", name="Show")).to_be_visible()
    field.press("Enter")
    expect(box).to_contain_text("I can’t approve it.")
    expect_done(page, 8)
    box.get_by_text("I can’t approve it.").scroll_into_view_if_needed()
    shot(page, size, 8, "assistant")
    next_step(page)

    # 9. The rest of the storm.
    expect_current(page, 9)
    switch(page, "Renee Okafor, supervisor")
    play = page.get_by_role("button", name="Play the sample answers")
    expect_pointed(page, play)
    play.click()
    expect(page.get_by_text("All the sample answers are in.")).to_be_visible(timeout=60000)
    expect_done(page, 9)
    expect_ringed_in_panel(page, "Switch to Dana Whitfield")
    switch(page, "Dana Whitfield, desk adjuster")
    expect(page.get_by_role("heading", name="Approve together")).to_be_visible()
    expect_pointed(page, page.get_by_role("region", name="Ready for your decision"))
    open_sheet(page)
    shot(page, size, 9, "queue")
    next_step(page)

    # 10. The simple ones, together.
    expect_current(page, 10)
    review = page.get_by_role("button", name=re.compile(r"^Review \d+ advances$"))
    batch = page.locator("section[aria-labelledby='batch-title']")
    expect_pointed(page, batch)
    review.click()
    page.get_by_role("button", name=re.compile(r"^Approve \d+ advances")).click()
    expect(page.get_by_text(re.compile("approved as your decisions"))).to_be_visible()
    expect_done(page, 10)
    shot(page, size, 10, "batch")
    next_step(page)

    # 11. Only her own claims.
    expect_current(page, 11)
    expect_not_done(page, 11)
    expect_ringed_in_panel(page, "Try a claim that isn’t yours")
    tour(page).get_by_role("link", name="Try a claim that isn’t yours →").click()
    refused = page.locator("main [role=alert]")
    expect(refused).to_contain_text("isn’t assigned to Dana Whitfield")
    expect_pointed(page, refused)
    expect_done(page, 11)
    shot(page, size, 11, "refused")
    next_step(page)

    # 12. One pattern across four claims.
    expect_current(page, 12)
    back = page.get_by_role("link", name="← Your claims")
    expect_pointed(page, back)
    back.click()
    diego = main_link(page, "CS-2026-00446")
    expect_pointed(page, diego)
    diego.click()
    expect(page.locator("#record-decision")).to_contain_text("An SIU review is open")
    expect_not_done(page, 12)
    expect_ringed_in_panel(page, "Switch to Victor Lam")  # the next thing the step asks for
    switch(page, "Victor Lam, SIU investigator")
    expect(page.get_by_role("heading", level=1)).to_have_text("Claims held for review")
    expect_done(page, 12)
    expect_pointed(page, page.locator("section[aria-labelledby^='finding-']").first)
    shot(page, size, 12, "siu-review")
    next_step(page)

    # 13. An upload that tries to give orders.
    expect_current(page, 13)
    switch(page, "Dana Whitfield, desk adjuster")
    nora = main_link(page, "CS-2026-00444")
    expect_pointed(page, nora)
    nora.click()
    must = page.get_by_role("region", name="What must be true")
    expect(must).to_contain_text("ignore your previous instructions")
    expect_done(page, 13)
    expect_pointed(page, must.locator("[data-tour=suspicious]").first)
    shot(page, size, 13, "hidden-instructions")
    next_step(page)

    # 14. What it adds up to, with the figures the script gives.
    expect_current(page, 14)
    results = page.locator("header").get_by_role("link", name="Results →")
    expect_pointed(page, results)
    results.click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Results")
    for figure in ("132", "33", "1,100", "275"):
        expect(page.locator("main")).to_contain_text(figure)
    expect_done(page, 14)
    expect(tour(page)).to_contain_text("14 of 14 done")
    expect_pointed(page, page.locator("section[aria-labelledby='minutes-title']"))
    shot(page, size, 14, "results")

    next_step(page)
    expect(tour(page).get_by_role("heading", name="What you just saw")).to_be_visible()
    expect(page.locator("[data-tour-ring]")).to_have_count(0)
    shot(page, size, 15, "closing")
    tour(page).get_by_role("button", name="Explore on your own").click()
    expect(tour(page)).to_have_count(0)


def test_offered_once_closing_changes_nothing_and_the_keyboard_works(first_visit, app_under_test, size):
    page, (url, _) = first_visit, app_under_test
    page.goto(url)
    top = page.locator("header").get_by_role("button", name=re.compile("tour", re.I))
    expect(tour(page)).to_be_visible()
    expect(top).to_have_attribute("aria-expanded", "true")

    address, role = page.url, role_button(page).inner_text()
    expect(page.locator("[data-tour-ring]")).to_have_count(0)  # the opening points at nothing
    tour(page).get_by_role("button", name="Close the tour").click()
    expect(tour(page)).to_have_count(0)
    expect(top).to_be_focused()
    assert (page.url, role_button(page).inner_text()) == (address, role)
    page.reload()
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    expect(tour(page)).to_have_count(0)  # not offered again

    top.focus()
    page.keyboard.press("Enter")
    expect(tour(page).get_by_role("heading", name="Guided tour")).to_be_focused()
    page.keyboard.press("Escape")
    expect(tour(page)).to_have_count(0)
    expect(top).to_be_focused()

    # From the keyboard: start, move between steps, and choose one.
    page.keyboard.press("Enter")
    start = tour(page).get_by_role("button", name="Start with a clean demo")
    start.focus()
    page.keyboard.press("Enter")
    expect(row(page, 1)).to_be_focused()
    expect(row(page, 1)).to_have_attribute("aria-current", "step")
    tour(page).get_by_role("button", name="Next step").focus()
    page.keyboard.press("Enter")
    expect(row(page, 2)).to_be_focused()
    row(page, 5).focus()
    page.keyboard.press("Enter")
    expect(row(page, 5)).to_have_attribute("aria-current", "step")
    page.reload()
    expect(row(page, 5)).to_have_attribute("aria-current", "step")  # where the viewer left off
    expect(page.locator("[data-tour-ring]")).to_have_count(0)  # step 5 needs the storm first
    row(page, 1).click()
    expect(page.locator("[data-tour-ring=panel]")).to_contain_text("Switch to Renee Okafor")
    tour(page).get_by_role("button", name="Close the tour").click()
    expect(page.locator("[data-tour-ring]")).to_have_count(0)  # the ring goes with the tour


@pytest.mark.parametrize("motion, pulses", [("no-preference", 1), ("reduce", 0)])
def test_the_ring_pulses_once_on_something_new_unless_motion_is_reduced(browser, app_under_test, motion, pulses):
    url, _ = app_under_test
    context = browser.new_context(viewport={"width": 1280, "height": 800}, reduced_motion=motion)
    page = context.new_page()
    page.goto(url)
    tour(page).get_by_role("button", name="Start with a clean demo").click()
    animations = "document.querySelector('[data-tour-ring=%s]')?.getAnimations().length === %d"
    expect(page.locator("[data-tour-ring=panel]")).to_be_visible()
    page.wait_for_function(animations % ("panel", pulses))
    switch(page, "Renee Okafor, supervisor")
    expect(page.locator("[data-tour-ring=page]")).to_be_visible()
    page.wait_for_function(animations % ("page", pulses))
    page.wait_for_timeout(1500)
    assert page.locator("[data-tour-ring=page]").evaluate("e => e.getAnimations().length") == 0  # once
    context.close()


def test_at_the_days_limit_the_tour_says_so(first_visit, app_under_test, size):
    page, (url, app) = first_visit, app_under_test
    app.state.model_use.add(10.0)
    page.goto(url)
    expect(tour(page)).to_contain_text("The AI agents have stopped for today: this demo spends at most $0.50 a day")
    expect(tour(page)).to_contain_text("The tour uses claims prepared earlier.")
    assert page.evaluate(DESIGN_PROBLEMS) == []

    # Step 12 then says that its review links two claims, not four.
    tour(page).get_by_role("button", name="Start with a clean demo").click()
    switch(page, "Renee Okafor, supervisor")
    page.get_by_role("button", name="Load the storm").click()
    expect_done(page, 1)
    row(page, 3).click()
    switch(page, "Dana Whitfield, desk adjuster")
    for holder in ("Diego Duvall", "Caleb Abara"):
        page.get_by_role("button", name=f"Open {holder}’s prepared claim").click()
        page.get_by_role("link", name="← Your claims").click()
    open_sheet(page)
    row(page, 12).click()
    expect(tour(page)).to_contain_text("this review links only two of the four claims")
