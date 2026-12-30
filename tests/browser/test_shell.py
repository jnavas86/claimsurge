"""Walks the app shell in a real browser, at desktop and phone size, and takes screenshots.

Build the screens first (scripts\\check.ps1 does), and get Playwright's browser once:
    .venv\\Scripts\\python.exe -m playwright install chromium
Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import access, sample_data
from app.agents import team
from app.agents.evidence import Reading
from app.agents.policyholder_assistant import Written
from app.api.cases import agent_team
from app.connector import APPROVED
from app.findings import Findings
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system

ROOT = Path(__file__).parents[2]
SHOTS = Path(os.environ.get("CLAIMSURGE_SCREENSHOTS") or ROOT / "test-results" / "screenshots")
SIZES = {"desktop": (1440, 900), "phone": (390, 844)}
ROLES = {
    "Policyholder": "Your claim",
    "Desk adjuster": "Your claims",
    "Supervisor": "Hurricane Calista",
    "SIU investigator": "Claims held for review",
}

# What design.md forbids or requires, checked on the page as the browser draws it.
DESIGN_PROBLEMS = """() => {
    const problems = [];
    for (const element of document.querySelectorAll('body *')) {
        const style = getComputedStyle(element);
        if (style.boxShadow !== 'none') problems.push(`shadow on <${element.tagName}>`);
        const height = element.getBoundingClientRect().height;
        if (element.matches('a, button, [role^=menuitem]') && height > 0 && height < 44)
            problems.push(`${element.textContent} is ${height}px tall, under 44`);
    }
    if (document.documentElement.scrollWidth > window.innerWidth) problems.push('scrolls sideways');
    return problems;
}"""


@pytest.fixture(scope="module")
def url():
    """The app in local mode, on a free port, as run-local.ps1 starts it: made-up data in memory."""
    assert (ROOT / "app" / "static" / "index.html").exists(), "build the screens first: scripts\\check.ps1"
    port = free_port()
    env = {**os.environ, "CLAIMSURGE_LOCAL_MODE": "1"}
    env.pop("WEBSITE_SITE_NAME", None)
    env.pop("COSMOS_ENDPOINT", None)
    env.pop("FOUNDRY_PROJECT_ENDPOINT", None)  # no model is ever called here
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT,
        env=env,
    )
    address = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(f"{address}/api/roles", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    else:
        server.kill()
        pytest.fail("the app didn't start")
    yield address
    server.terminate()
    server.wait()


def free_port():
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return free.getsockname()[1]


class RecordedAgent:
    """Answers as the evidence agent did in task 11's benchmark, so no model is called."""

    def __init__(self):
        results = json.loads((ROOT / "docs" / "evaluation" / "checklist-results.json").read_text(encoding="utf-8"))
        self.claims = results["runs"][0]["claims"]

    async def read(self, claim):
        findings = Findings.model_validate(self.claims[claim.claim_id]["findings"])
        usage = {"input_token_count": 3600, "output_token_count": 430}
        return Reading(findings, "recorded", "gpt-6-luna", 0.1, usage)


class SilentAgent:
    """An evidence agent that never answers."""

    async def read(self, claim):
        return Reading(None, "recorded", "gpt-6-luna", 0.1, {}, "TimeoutError: made up")


class ScriptedCoordinator:
    """Has what arrived read, then asks for the window photos while no picture shows the windows damaged, as the
    published coordinator did on CS-2026-00440 (docs/evaluation/coordinator.md)."""

    model, version = "gpt-6-luna", "recorded"

    async def run(self, briefing, implementations, calls):
        calls.append({"seconds": 1.9, "input_token_count": 1200, "output_token_count": 120})
        heard = await implementations["ask_evidence_agent"](
            reason="Something has arrived that hasn't been read, so the evidence agent should read it.")
        words = ("Nothing is missing or unsure, so it's ready for an adjuster's decision."
                 if "unsure" not in heard and "missing" not in heard else "What's left needs a person.")
        if "No picture shows damage to the windows" in heard:
            calls.append({"seconds": 3.7, "input_token_count": 400, "output_token_count": 100})
            await implementations["ask_policyholder_assistant"](
                what="Photos of the two cracked windows.",
                reason="The estimate charges for window repairs, but no picture shows window damage.")
            words = "Waiting for the policyholder's photos of the windows."
        calls.append({"seconds": 2.3, "input_token_count": 300, "output_token_count": 40})
        return words


class ScriptedAssistant:
    async def write(self, what, case):
        return Written("Please send clear photos of the two cracked windows you mentioned. They’ll help us document "
                       "the damage from Hurricane Calista.",
                       {"model": "gpt-6-luna", "seconds": 1.0, "cost_usd": 0.00004, "outcome": "Answered"})


@pytest.fixture
def agent():
    """The evidence agent the app in `insurer` calls. A test can put another in `.reader`, or None for no agents."""
    return SimpleNamespace(reader=RecordedAgent())


@pytest.fixture
def clock():
    """The app's clock in `insurer`, which a test can move `ahead` of the real one."""
    return SimpleNamespace(ahead=timedelta())


@pytest.fixture
def insurer(agent, clock):
    """The app in local mode, so a test can write into its claims system and see what it served."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    app = create_app(
        True, claims=claims, store=working_store.in_memory(), now=lambda: datetime.now(timezone.utc) + clock.ahead
    )
    app.dependency_overrides[agent_team] = lambda: agent.reader and team.Team(
        ScriptedCoordinator(), agent.reader, ScriptedAssistant())
    served = []

    @app.middleware("http")
    async def record(request, call_next):
        served.append(request.url.path)
        return await call_next(request)

    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", claims, served
    server.should_exit = True
    thread.join()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture(params=SIZES)
def size(request):
    return request.param


@pytest.fixture
def page(browser, size):
    width, height = SIZES[size]
    context = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
    # The guided tour, already closed: it's offered on a first visit only, and tests\browser\test_tour.py walks it.
    context.add_init_script("localStorage.setItem('claimsurge.tour', JSON.stringify({open: false, at: 0}))")
    yield context.new_page()
    context.close()


def shot(page, size, name, full_page=True):
    page.mouse.move(0, 0)  # no hover effect in the picture
    page.evaluate("document.fonts.ready.then(() => null)")
    page.screenshot(path=SHOTS / f"{size}-{name}.png", full_page=full_page)


def role_button(page):
    return page.locator("header [aria-haspopup=menu]")


def test_every_role_and_the_design_rules(page, url, size):
    page.goto(url)
    expect(role_button(page)).to_have_text(re.compile("desk adjuster", re.I), use_inner_text=True)
    assert page.evaluate("document.fonts.ready.then(() => [...document.fonts].some("
                         "f => f.family.includes('DM Sans') && f.status === 'loaded'))"), "DM Sans didn't load"
    shot(page, size, "adjuster")
    side = "24px" if size == "phone" else "48px"
    for part in ("header", "main"):
        expect(page.locator(part)).to_have_css("padding-left", side)
        expect(page.locator(part)).to_have_css("padding-right", side)

    role_button(page).click()
    expect(page.get_by_role("menuitemradio")).to_have_count(5)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "role-menu")
    page.keyboard.press("Escape")

    for role, heading in ROLES.items():
        role_button(page).click()
        page.get_by_role("menuitemradio", name=re.compile(f"^{role}")).first.click()
        expect(page.get_by_role("menu")).to_be_hidden()
        expect(role_button(page)).to_have_text(re.compile(role, re.I), use_inner_text=True)
        expect(page.get_by_role("heading", level=1)).to_have_text(heading)
        assert page.evaluate(DESIGN_PROBLEMS) == []
        shot(page, size, role.split()[0].lower() if role != "Desk adjuster" else "adjuster")


def test_the_chosen_role_stays_after_a_reload_and_a_reset(page, url, size):
    page.goto(url)
    role_button(page).click()
    page.get_by_role("menuitemradio", name=re.compile("^Supervisor")).click()
    page.reload()
    page.get_by_role("button", name="Reset demo").click()
    expect(page.get_by_role("status")).to_have_text("Demo reset.")
    expect(role_button(page)).to_have_text(re.compile("supervisor", re.I), use_inner_text=True)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "reset")

    page.route("**/api/reset", lambda route: route.abort())
    page.get_by_role("button", name="Reset demo").click()
    expect(page.get_by_role("status")).to_have_text("The reset didn’t work. Try again.")


def test_keyboard_alone_can_switch_roles(page, url):
    page.goto(url)
    expect(role_button(page)).to_be_visible()
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name=re.compile("^Results"))).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name=re.compile("^Claims system"))).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.get_by_role("button", name=re.compile("tour", re.I))).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Reset demo")).to_be_focused()
    page.keyboard.press("Tab")
    expect(role_button(page)).to_be_focused()
    assert role_button(page).evaluate("e => getComputedStyle(e).outlineStyle") == "solid", "no focus ring"
    page.keyboard.press("Enter")
    expect(page.get_by_role("menuitemradio").first).to_be_focused()
    page.keyboard.press("Enter")
    expect(role_button(page)).to_have_text(re.compile("policyholder", re.I), use_inner_text=True)
    expect(role_button(page)).to_be_focused()


def test_loading_then_a_load_error_with_a_way_out(page, url, size):
    held = []
    page.route("**/api/roles", held.append)
    page.goto(url)
    expect(page.get_by_label("Loading")).to_be_visible()
    shot(page, size, "loading")
    held[0].abort()
    expect(page.get_by_role("alert")).to_contain_text("ClaimSurge couldn’t load.")
    expect(page.get_by_role("button", name="Reload the page")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "error")


def test_records_reach_the_claims_system_screen_without_a_reload(page, insurer, size):
    url, claims, _ = insurer
    page.goto(url)
    page.get_by_role("link", name=re.compile("^Claims system")).click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Claims")
    rows = page.get_by_role("listitem")
    expect(rows).to_have_count(200)  # the policies
    expect(page.get_by_text("Claims will appear here once a policyholder confirms one.")).to_be_visible()

    claims.file_claim("CS-2026-00417", policy_id="HO-3 884120", loss_date="2026-10-08", description="Roof gone")
    decision = claims.record_decision("CS-2026-00417", outcome=APPROVED, amount=2400, adjuster="Dana Whitfield")
    claims.request_payment("CS-2026-00417", decision["id"])

    expect(rows).to_have_count(201, timeout=15000)
    for text in ("Marisol Vega", "loss on Oct 8", "Approved $2,400 by Dana Whitfield", "Payment of $2,400 requested"):
        expect(rows.first).to_contain_text(text)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "claims-system", full_page=False)  # the list is 200 rows long


def test_a_claims_system_load_error_with_a_way_out(page, insurer, size):
    url, _, _ = insurer
    page.route("**/api/claims-system/**", lambda route: route.abort())
    page.goto(f"{url}/claims-system")
    expect(page.get_by_role("alert")).to_contain_text("The claims system couldn’t be reached.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    page.unroute("**/api/claims-system/**")
    page.get_by_role("button", name="Try again").click()
    expect(page.get_by_role("listitem")).to_have_count(200)


def switch_to(page, role):
    role_button(page).click()
    page.get_by_role("menuitemradio", name=re.compile(f"^{role}")).first.click()  # Marisol Vega comes first
    expect(page.get_by_role("menu")).to_be_hidden()


def load_storm(page, url):
    """The storm, loaded without walking through the supervisor's screen. A change has to say who is acting."""
    page.request.post(f"{url}/api/storm", headers={"x-claimsurge-person": "supervisor"})


def queue_rows(page):
    """The rows of the adjuster's queue, not the claims prepared earlier offered beside it."""
    return page.locator("main > div").get_by_role("listitem")


# The design's 44px for the choices too, which aren't buttons or links.
SHORT_CHOICES = """() => [...document.querySelectorAll('.fui-Radio, .fui-Checkbox')]
    .filter(choice => choice.getBoundingClientRect().height < 44).map(choice => choice.textContent)"""


def open_my_home(page):
    page.get_by_role("link", name="Check on your home").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Your home")


def test_the_policyholder_confirms_damage_on_their_phone(page, insurer, size):
    url, claims, _ = insurer
    page.goto(url)
    load_storm(page, url)  # the supervisor's button is walked through above
    switch_to(page, "Policyholder")

    messages = page.get_by_role("list", name="Messages").get_by_role("listitem")
    expect(messages).to_have_count(1)
    for words in ("AI assistant", "I’m writing because", "Dana Whitfield, Florida adjuster license DEMO-0002"):
        expect(messages.first).to_contain_text(words)
    call = messages.first.get_by_role("link", name="To reach a person, call (941) 555-0100.")
    expect(call).to_have_attribute("href", "tel:+19415550100")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "policyholder-message")

    open_my_home(page)
    expect(page.get_by_text("pictures of your home taken from above, before and after the storm")).to_be_visible()
    for address, shown in pictures_shown(page):
        assert address.endswith("&width=344") and 150 <= shown <= 171, f"{address} fetched for {shown} shown"
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("button", name="File my claim").click()
    expect(page.get_by_role("alert")).to_have_text("Say whether you can live there, then file.")
    page.get_by_role("radio", name="No, I can’t stay there").check()
    page.get_by_role("checkbox", name="Roof from the back yard").check()
    page.locator("label[for=photo_living-room-ceiling] img").click()  # tapping the photo picks it
    expect(page.get_by_role("checkbox", name="Living room ceiling")).to_be_checked()
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == [] and page.evaluate(SHORT_CHOICES) == []
    shot(page, size, "policyholder-form")

    page.get_by_role("button", name="File my claim").click()
    heading = page.get_by_role("heading", name="Your claim is filed")
    expect(heading).to_be_focused()
    expect(page.get_by_text("What happens next")).to_be_visible()
    [claim] = claims.claims()
    assert (claim["claim_id"], claim["policy_id"]) == ("CS-2026-00417", "HO-3 884120")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "policyholder-filed")

    page.get_by_role("link", name="← Messages").click()
    expect(messages).to_have_count(3)
    expect(messages.nth(1)).to_contain_text("You, ")
    expect(messages.nth(1)).to_contain_text("I added 2 photos.")
    expect(messages.nth(1).get_by_role("img")).to_have_count(2)
    expect(messages.nth(2)).to_contain_text("I filed claim CS-2026-00417 with your insurer")
    expect(page.get_by_role("link", name="See your case")).to_be_visible()
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "policyholder-thread")

    switch_to(page, "Desk adjuster")
    expect(page.get_by_role("listitem").first).to_contain_text("Claim filed")


def test_no_damage_closes_the_case_and_files_nothing(page, insurer, size):
    url, claims, _ = insurer
    page.goto(url)
    load_storm(page, url)
    switch_to(page, "Policyholder")
    open_my_home(page)
    page.get_by_role("radio", name="No damage").check()
    expect(page.get_by_text("No claim will be filed, and your case will close.")).to_be_visible()
    pictures_shown(page)
    assert page.evaluate(DESIGN_PROBLEMS) == [] and page.evaluate(SHORT_CHOICES) == []
    shot(page, size, "policyholder-no-damage")

    page.get_by_role("button", name="Close my case").click()
    expect(page.get_by_role("heading", name="Your case is closed")).to_be_focused()
    assert claims.claims() == []
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "policyholder-closed")

    switch_to(page, "Desk adjuster")
    expect(page.get_by_text("19 cases are open for Hurricane Calista. 1 closed with no damage.")).to_be_visible()
    row = page.get_by_role("listitem").first
    expect(row).to_contain_text("Closed, no damage reported")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "cases-closed", full_page=False)
    row.get_by_role("link").click()
    expect(page.get_by_text("Closed: the policyholder reported no damage. No claim was filed.")).to_be_visible()


def test_policyholder_errors_with_a_way_out(page, insurer, size):
    url, claims, _ = insurer
    page.goto(url)
    load_storm(page, url)
    page.route("**/api/policyholder", lambda route: route.abort())
    switch_to(page, "Policyholder")
    expect(page.get_by_role("alert")).to_contain_text("Your messages couldn’t be read.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    page.unroute("**/api/policyholder")
    page.get_by_role("button", name="Try again").click()

    open_my_home(page)
    page.route("**/api/policyholder/answer", lambda route: route.abort())
    page.get_by_role("radio", name="No damage").check()
    page.get_by_role("button", name="Close my case").click()
    expect(page.get_by_role("alert")).to_have_text("That didn’t send. Try again.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    page.unroute("**/api/policyholder/answer")
    page.get_by_role("button", name="Close my case").click()
    expect(page.get_by_role("heading", name="Your case is closed")).to_be_visible()
    assert claims.claims() == []


def pictures_shown(page, count=2):
    """The pictures, once all have arrived: the address the browser asked for, and the width shown."""
    images = page.locator("figure img")
    expect(images).to_have_count(count)
    page.wait_for_function("[...document.querySelectorAll('figure img')].every(i => i.complete && i.naturalWidth)")
    return [image.evaluate("i => [i.currentSrc, i.getBoundingClientRect().width]") for image in images.all()]


def test_the_supervisor_loads_the_storm_and_the_adjuster_opens_a_case(page, insurer, size):
    url, claims, served = insurer
    page.goto(url)
    expect(page.get_by_text("No storm is loaded yet.")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "no-storm")

    page.get_by_role("button", name="Switch to the supervisor").click()
    expect(page.get_by_text("Loading the storm opens a case for each of the 129 homes in its path.")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "storm-to-load")

    page.get_by_role("button", name="Load the storm").click()
    expect(page.get_by_text("cases opened")).to_be_visible()
    expect(page.get_by_role("region", name="Cases opened")).to_contain_text("129")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "storm-loaded")

    page.get_by_role("button", name="Back to the adjuster’s queue").click()
    expect(page.get_by_text("20 cases are open for Hurricane Calista.")).to_be_visible()  # the adjuster's own
    rows = queue_rows(page)
    expect(rows).to_have_count(20)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "cases", full_page=False)  # the list is 20 rows long

    rows.first.get_by_role("link").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Marisol Vega")
    expect(page.get_by_text("Case CS-2026-00417 · Policy HO-3 884120")).to_be_visible()
    for address, shown in pictures_shown(page):  # four across, as on the approved design
        assert address.endswith("&width=344") and 150 <= shown <= 210, f"{address} fetched for {shown} shown"
    expect(page.get_by_text("All images in this demo are AI-generated.")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "case")

    page.reload()  # the browser kept the pictures
    pictures_shown(page)
    assert sum("/pictures/" in path for path in served) == 2, "a picture was fetched again"

    page.goto(f"{url}/#CS-2026-01001")  # a case that isn't the adjuster's
    expect(page.get_by_role("alert")).to_have_text(
        "CS-2026-01001 isn’t assigned to Dana Whitfield, so it can’t be opened."
    )
    expect(page.locator("img")).to_have_count(0)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "case-refused")

    page.get_by_role("button", name="Reset demo").click()
    expect(page.get_by_text("No storm is loaded yet.")).to_be_visible()
    assert claims.claims() == []


def test_access_that_has_ended_says_so(page, insurer, clock, size):
    url, _, _ = insurer
    page.goto(url)
    load_storm(page, url)
    page.reload()
    rows = queue_rows(page)
    expect(rows).to_have_count(20)

    clock.ahead = access.ASSIGNED_FOR  # past the end of the assignment, without waiting for it
    rows.first.get_by_role("link").click()
    expect(page.get_by_role("alert")).to_contain_text("Dana Whitfield’s access to CS-2026-00417 ended on")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "case-ended")

    page.reload()
    page.get_by_role("link", name="← Your claims").click()
    expect(page.get_by_role("alert")).to_have_text("No claims are assigned to you now.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "cases-ended")


def test_storm_and_case_errors_with_a_way_out(page, insurer, size):
    url, _, _ = insurer
    page.route("**/api/cases", lambda route: route.abort())
    page.goto(url)
    expect(page.get_by_role("alert")).to_contain_text("The cases couldn’t be read.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "cases-error")
    page.unroute("**/api/cases")
    page.get_by_role("button", name="Try again").click()
    expect(page.get_by_text("No storm is loaded yet.")).to_be_visible()

    page.route("**/api/storm", lambda route: route.abort() if route.request.method == "POST" else route.continue_())
    page.get_by_role("button", name="Switch to the supervisor").click()
    page.get_by_role("button", name="Load the storm").click()
    expect(page.get_by_role("alert")).to_have_text("The storm didn’t load. Try again.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    page.unroute("**/api/storm")
    page.get_by_role("button", name="Load the storm").click()
    expect(page.get_by_text("cases opened")).to_be_visible()


def demo_control(page):
    return page.get_by_role("region", name="Demo control")


def hold_step(page, number):
    """Holds the demo control's `number`th step until the test lets it go. Returns the steps sent and the held."""
    sent, held = [], []

    def step(route):
        if route.request.method != "POST":
            return route.continue_()
        sent.append(route)
        if len(sent) == number:
            held.append(route)
        else:
            route.continue_()

    page.route("**/api/demo/sample-answers**", step)
    return sent, held


def shot_down_to(page, size, name, last):
    """A screenshot from the top of the page to the bottom of `last`, without the long list below it."""
    page.mouse.move(0, 0)
    page.evaluate("document.fonts.ready.then(() => window.scrollTo(0, 0))")
    end = last.bounding_box()
    clip = {"x": 0, "y": 0, "width": SIZES[size][0], "height": end["y"] + end["height"] + 48}
    page.screenshot(path=SHOTS / f"{size}-{name}.png", full_page=True, clip=clip)


class SeesWindowPhotos(RecordedAgent):
    """The benchmark's answer, seeing the windows damaged once photos of them arrive. It takes a moment, so the phone
    can be seen waiting."""

    async def read(self, claim):
        await asyncio.sleep(1.5)
        reading = await super().read(claim)
        if any("window" in photo.name for photo in claim.photos):
            windows = next(part for part in reading.findings.estimate_parts if part.part == "windows")
            windows.shown, windows.seen = True, "The glass of both side windows is cracked."
        return reading


def test_the_policyholder_sends_the_photos_asked_for_and_the_checklist_updates(page, insurer, agent, size):
    url, claims, _ = insurer
    agent.reader = SeesWindowPhotos()
    page.goto(url)
    load_storm(page, url)
    role_button(page).click()
    page.get_by_role("menuitemradio", name=re.compile("^Policyholder Lucia Ibarra")).click()
    open_my_home(page)
    page.get_by_role("radio", name="Yes, it’s damaged").check()
    page.get_by_role("radio", name="Yes, I can stay there").check()
    page.get_by_role("checkbox", name="Roof").check()
    page.get_by_role("button", name="File my claim").click()
    checking = page.get_by_role("status").filter(has_text="checking your claim")
    expect(checking).to_be_visible()
    pictures_shown(page)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "photos-checking")

    # The request arrives on the phone by itself, without a reload.
    expect(page.get_by_role("heading", name="We need more photos")).to_be_visible(timeout=20000)
    expect(page.get_by_role("main")).to_contain_text("two cracked windows")
    expect(page.get_by_role("checkbox", name="Front side window")).to_be_visible()
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == [] and page.evaluate(SHORT_CHOICES) == []
    shot(page, size, "photos-asked")

    page.get_by_role("link", name="← Messages").click()
    expect(page.get_by_role("link", name="Send photos")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "photos-asked-message")
    page.get_by_role("link", name="Send photos").click()

    page.get_by_role("button", name="Send photos").click()
    expect(page.get_by_role("alert")).to_have_text("Pick a photo, then send.")
    page.get_by_role("checkbox", name="Front side window").check()
    page.get_by_role("checkbox", name="Back side window").check()
    page.get_by_role("button", name="Send photos").click()
    expect(page.get_by_role("heading", name="Your claim is filed")).to_be_focused()
    expect(page.get_by_text("Thanks, your photos are in.")).to_be_visible()
    expect(checking).to_be_visible()
    expect(checking).to_be_hidden(timeout=20000)
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "photos-sent")

    page.get_by_role("link", name="← Messages").click()
    last = page.get_by_role("list", name="Messages").get_by_role("listitem").last
    expect(last).to_contain_text("I added 2 photos.")
    expect(last.get_by_role("img")).to_have_count(2)
    assert claims.claims()[0]["claim_id"] == "CS-2026-00440"

    switch_to(page, "Desk adjuster")
    page.goto(f"{url}/#CS-2026-00440")
    must = page.get_by_role("region", name="What must be true").get_by_role("listitem")
    expect(must).to_have_count(5)
    for row in must.all():
        expect(row).to_contain_text("Established")
    expect(page.locator("section[aria-labelledby=decision-title]")).to_contain_text("$2,721")
    log = page.get_by_role("region", name="Claim history")
    for words in ("The requested photos arrived.", "Asked the policyholder assistant for"):
        expect(log).to_contain_text(words)
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "photos-checklist")


def test_the_demo_control_fills_the_queue(page, insurer, size):
    url, claims, _ = insurer
    page.goto(url)
    load_storm(page, url)
    photos = ["photo_roof-from-the-back-yard", "photo_living-room-ceiling"]
    page.request.post(f"{url}/api/policyholder/answer", headers={"x-claimsurge-person": "policyholder"},
                      data={"damaged": True, "livable": False, "photos": photos})
    switch_to(page, "Supervisor")
    control = demo_control(page)
    expect(control.get_by_role("button", name="Play the sample answers")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "supervisor-demo-control")

    _, held = hold_step(page, 3)
    control.get_by_role("button", name="Play the sample answers").click()
    expect(control.get_by_role("status")).to_contain_text("Claim 3 of 18.")  # hers was worked when she answered
    expect(control.get_by_role("button", name="Playing the sample answers…")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "supervisor-demo-running")

    switch_to(page, "Desk adjuster")  # the control carries on, and the queue fills
    working = page.get_by_role("main").get_by_role("status")
    expect(working).to_contain_text("2 of 18 done")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "queue-filling", full_page=False)
    held[0].continue_()
    expect(working).to_be_hidden(timeout=30000)

    ready = page.get_by_role("region", name="Ready for your decision").get_by_role("listitem")
    for words in ("Yuki Marsh", "Destroyed", "Evidence complete", "Policy limit: $290,000", "simulated answer"):
        expect(ready.nth(0)).to_contain_text(words)
    # Urgency first, and among claims as urgent, the fewest days left.
    for words in ("Caleb Abara", "Unlivable", "6 days left", "Living-expense advance: $3,000"):
        expect(ready.nth(1)).to_contain_text(words)
    hers = ready.filter(has_text="Marisol Vega")
    for words in ("Unlivable", "Evidence incomplete", "Living-expense advance: $2,400", "60 days left"):
        expect(hers).to_contain_text(words)
    expect(hers).not_to_contain_text("simulated")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot_down_to(page, size, "queue", page.get_by_role("region", name="Not ready yet"))
    shot(page, size, "queue-top", full_page=False)

    ready.nth(0).get_by_role("link").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Yuki Marsh")
    for words in ("Destroyed", "Evidence complete", "Simulated answer, played by the demo control."):
        expect(page.get_by_role("main")).to_contain_text(words)
    pictures_shown(page, count=4)  # the aerial pair and the two photos
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "case-labels", full_page=False)

    switch_to(page, "Supervisor")
    expect(control.get_by_role("status")).to_have_text("All the sample answers are in.")
    expect(control).to_contain_text("19 claims checked, $")
    expect(control).to_contain_text("1 sample policyholder hasn’t been reached")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "supervisor-demo-done")

    filed = claims.claims()
    assert len(filed) == 19 and sum(c["description"].startswith("Simulated answer") for c in filed) == 18
    page.goto(f"{url}/claims-system")
    expect(page.get_by_text("Simulated answer, played by the demo control").first).to_be_visible()


def test_a_reset_stops_the_demo_control(page, insurer):
    url, claims, _ = insurer
    page.goto(url)
    load_storm(page, url)
    switch_to(page, "Supervisor")
    control = demo_control(page)
    sent, held = hold_step(page, 1)
    control.get_by_role("button", name="Play the sample answers").click()
    expect(control.get_by_role("status")).to_contain_text("Claim 1 of 18.")

    page.get_by_role("button", name="Reset demo").click()
    expect(page.get_by_role("status").filter(has_text="Demo reset.")).to_be_visible()
    held[0].continue_()

    expect(control).to_contain_text("Load the storm first.")
    page.wait_for_timeout(1000)
    assert len(sent) == 1 and claims.claims() == [], "it carried on after the reset"


def test_the_demo_control_says_what_is_wrong(page, insurer, agent, size):
    url, _, _ = insurer
    page.goto(url)
    load_storm(page, url)
    agent.reader = None
    switch_to(page, "Supervisor")
    control = demo_control(page)
    expect(control).to_contain_text("The agents aren’t connected here")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "supervisor-demo-not-connected")

    agent.reader = SilentAgent()
    page.reload()
    control.get_by_role("button", name="Play the sample answers").click()
    expect(control.get_by_role("alert")).to_have_text("The evidence agent gave no answer for 3 claims. Try again.")
    expect(control.get_by_role("button", name="Play the sample answers")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "supervisor-demo-no-answer")

    page.route("**/api/demo/sample-answers**", lambda route: route.abort())
    control.get_by_role("button", name="Play the sample answers").click()
    expect(control.get_by_role("alert")).to_have_text("That didn’t work. Try again.")
    page.reload()
    expect(control.get_by_role("alert")).to_contain_text("The demo control couldn’t be read.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    page.unroute("**/api/demo/sample-answers**")
    control.get_by_role("button", name="Try again").click()
    expect(control.get_by_role("button", name="Play the sample answers")).to_be_visible()
