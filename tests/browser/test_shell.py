"""Walks the app shell in a real browser, at desktop and phone size, and takes screenshots.

Build the screens first (scripts\\check.ps1 does), and get Playwright's browser once:
    .venv\\Scripts\\python.exe -m playwright install chromium
Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import sample_data
from app.connector import APPROVED
from app.main import create_app
from tests.fake_cosmos import fake_claims_system

ROOT = Path(__file__).parents[2]
SHOTS = Path(os.environ.get("CLAIMSURGE_SCREENSHOTS") or ROOT / "test-results" / "screenshots")
SIZES = {"desktop": (1440, 900), "phone": (390, 844)}
ROLES = {
    "Policyholder": "Your claim",
    "Desk adjuster": "Your claims",
    "Supervisor": "Requests to decide",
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
    """The app in local mode, on a free port, with no claims system behind it."""
    assert (ROOT / "app" / "static" / "index.html").exists(), "build the screens first: scripts\\check.ps1"
    port = free_port()
    env = {**os.environ, "CLAIMSURGE_LOCAL_MODE": "1"}
    env.pop("WEBSITE_SITE_NAME", None)
    env.pop("COSMOS_ENDPOINT", None)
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


@pytest.fixture
def insurer():
    """The app in local mode with a claims system held in memory, so a test can write into it."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(True, claims=claims), port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", claims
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
    yield context.new_page()
    context.close()


def shot(page, size, name, full_page=True):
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
    expect(page.get_by_role("menuitemradio")).to_have_count(4)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "role-menu")
    page.keyboard.press("Escape")

    for role, heading in ROLES.items():
        role_button(page).click()
        page.get_by_role("menuitemradio", name=re.compile(f"^{role}")).click()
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
    expect(page.get_by_role("link", name=re.compile("^Claims system"))).to_be_focused()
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
    url, claims = insurer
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
    url, _ = insurer
    page.route("**/api/claims-system/**", lambda route: route.abort())
    page.goto(f"{url}/claims-system")
    expect(page.get_by_role("alert")).to_contain_text("The claims system couldn’t be reached.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    page.unroute("**/api/claims-system/**")
    page.get_by_role("button", name="Try again").click()
    expect(page.get_by_role("listitem")).to_have_count(200)
