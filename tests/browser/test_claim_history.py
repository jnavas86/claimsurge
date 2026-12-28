"""The claim's history (task 16b): everything that happened on Lucia Ibarra's claim, oldest first, with who did it,
after her photos, a question and a decision. It takes screenshots at desktop and phone size. Made-up agents answer,
so no model is called.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_claim_history.py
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
from tests.browser.test_assistant import Answering, Reading, Writer
from tests.browser.test_decision_view import PANEL, open_case, shot
from tests.browser.test_shell import (  # noqa: F401 (the fixtures)
    DESIGN_PROBLEMS, SHOTS, ScriptedCoordinator, browser, free_port, page, size,
)
from tests.fake_cosmos import fake_claims_system

CASE = "CS-2026-00440"
LUCIA = {"x-claimsurge-person": "policyholder-lucia"}
DANA = {"x-claimsurge-person": "adjuster"}
QUESTION = "Does her policy cover living expenses?"


@pytest.fixture
def worked():
    """The app with the storm loaded and made-up agents, on a free port."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    store = working_store.in_memory()
    cases.open_cases(claims, store)
    app = create_app(True, claims=claims, store=store)
    agents = team.Team(ScriptedCoordinator(), Reading(), Writer(), Answering())
    app.dependency_overrides[agent_team] = lambda: agents
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join()


def post(page, url, path, headers, data):
    reply = page.request.post(f"{url}{path}", headers=headers, data=data)
    assert reply.ok, f"{path}: {reply.status} {reply.text()}"


def agents_done(page, url):
    for _ in range(100):
        if not page.request.get(f"{url}/api/policyholder/working", headers=LUCIA).json()["working"]:
            return
        time.sleep(0.1)
    raise AssertionError("the agents are still working")


def test_it_tells_what_happened_in_order_and_only_her_decision_stands_out(page, worked, size):
    url = worked
    post(page, url, "/api/policyholder/answer", LUCIA, {"damaged": True, "livable": True, "photos": ["photo_roof"]})
    agents_done(page, url)
    time.sleep(1.1)  # her photos come later than the agents' last step, and times are kept to the second
    post(page, url, "/api/policyholder/photos", LUCIA,
         {"photos": ["photo_front-side-window", "photo_back-side-window"]})
    agents_done(page, url)
    post(page, url, f"/api/cases/{CASE}/questions", DANA, {"question": QUESTION})
    post(page, url, f"/api/cases/{CASE}/decisions", DANA, {"kind": "repair", "action": "approve", "amount": 2721})

    open_case(page, url, CASE)
    history = page.get_by_role("region", name="Claim history")
    expect(page.locator(PANEL)).to_contain_text("Nothing left to decide")
    rows = history.get_by_role("listitem")
    expected = [
        ("Rules", "Rule", "Opened the case"),
        ("Lucia Ibarra", "Policyholder", "Confirmed the home is damaged and can be lived in. Sent 1 photo: “Roof”."),
        ("Rules", "Rule", "Filed the claim in the claims system."),
        ("Rules", "Rule", "Filled the checklist"),
        ("Coordinator", "Agent", "Asked the evidence agent."),
        ("Evidence agent", "Agent", "Read 2 pictures from above, 1 photo"),
        ("Coordinator", "Agent", "Asked the policyholder assistant for:"),
        ("Policyholder assistant", "Agent", "Message on the case:"),
        ("Coordinator", "Agent", "Stopped."),
        ("Lucia Ibarra", "Policyholder", "Sent 2 photos: “Front side window” and “Back side window”."),
        ("Rules", "Rule", "Why: The requested photos arrived."),
        ("Coordinator", "Agent", "Asked the evidence agent."),
        ("Evidence agent", "Agent", "Read 2 pictures from above, 3 photos"),
        ("Coordinator", "Agent", "Stopped."),
        ("Dana Whitfield", "Adjuster", f"Asked the assistant: “{QUESTION}”"),
        ("Adjuster assistant", "Agent", "Answered."),
        ("Dana Whitfield", "Adjuster", "Approved the repair payment, $2,721."),
        ("Rules", "Rule", "Wrote the decision to the claims system. Requested the $2,721 payment."),
    ]
    expect(rows).to_have_count(len(expected))
    for index, (who, kind, words) in enumerate(expected):
        row = rows.nth(index)
        for text in (who, f"{kind} · ", words):
            expect(row).to_contain_text(text)

    # People show their initials. The marks are decoration: the tag says the kind in words.
    expect(rows.nth(1).locator("[aria-hidden=true]")).to_have_text("LI")
    expect(rows.nth(14).locator("[aria-hidden=true]")).to_have_text("DW")
    expect(rows.nth(4).locator("[aria-hidden=true] path")).to_have_attribute("stroke", "#111114")
    expect(history.get_by_role("link", name=f"Claims system, claim {CASE} →")).to_have_count(2)  # filed, decided
    decision = rows.nth(16).get_by_text("Approved the repair payment")
    expect(decision).to_have_css("color", "rgb(17, 17, 20)")
    expect(decision).to_have_css("font-weight", "500")
    expect(rows.nth(15).get_by_text("Answered.")).to_have_css("color", "rgb(107, 111, 118)")

    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "claim-history")
    if size == "phone":  # the assistant and the start of the history, as they sit below the claim
        page.evaluate("document.querySelector('section[aria-labelledby=ask-title]').scrollIntoView()")
        page.screenshot(path=SHOTS / f"{size}-assistant-and-history.jpg", quality=82)
