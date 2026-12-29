"""Walks the adjuster's decision view (capability 6, first criterion) in every state, at desktop and phone size,
and takes screenshots. No model is called: the evidence agent answers as it did in task 11's benchmark, and the
coordinator repeats the steps, words, times and costs of the real runs in docs/evaluation/coordinator.md.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser
Screenshots go to test-results\\screenshots, or to the folder named in CLAIMSURGE_SCREENSHOTS.
"""

import asyncio
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
import uvicorn
from playwright.sync_api import expect

from app import cases, claim_run, sample_data
from app.agents import team
from app.agents.policyholder_assistant import Written
from app.api.cases import agent_team
from app.main import create_app
from app.store import working_store
from tests.browser.test_shell import (  # noqa: F401 (the fixtures)
    DESIGN_PROBLEMS, SHOTS, RecordedAgent, SilentAgent, browser, free_port, page, size,
)
from tests.fake_cosmos import fake_claims_system
from tests.sample_answers import confirm, read_claim

MARISOL = "CS-2026-00417"  # unlivable, its advance ready, the repair still open
COMPLETE = "CS-2026-00435"  # everything established: a repair amount
ASKS = "CS-2026-00440"  # the estimate charges for windows no picture shows
SIMULATED = "CS-2026-00432"  # destroyed: the demo control plays the answer
NOT_REACHED = "CS-2026-00433"  # no reply yet
OVERCHARGED = "CS-2026-00445"  # its estimate charges for 2,800 sq ft of shingles on a 1,500 sq ft roof
PANEL = "section[aria-labelledby=decision-title]"


class Benchmarked(RecordedAgent):
    """The evidence agent's answers in task 11's benchmark, with the time and tokens each of those runs took."""

    async def read(self, claim):
        reading = await super().read(claim)
        run = self.claims[claim.claim_id]
        reading.seconds = run["seconds"]
        reading.usage = {"input_token_count": run["input_tokens"], "output_token_count": run["output_tokens"]}
        return reading


@pytest.fixture
def stormed():
    """The app in local mode with the storm loaded, on a free port: its address, claims system and store."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    store = working_store.in_memory()
    cases.open_cases(claims, store)
    app = create_app(True, claims=claims, store=store)
    app.dependency_overrides[agent_team] = lambda: None  # the checks work the claims themselves
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", claims, store
    server.should_exit = True
    thread.join()


def shot(page, size, name, full_page=True):
    """A screenshot, as JPEG to keep the repository small."""
    page.mouse.move(0, 0)  # no hover effect in the picture
    page.evaluate("document.fonts.ready.then(() => window.scrollTo(0, 0))")
    page.screenshot(path=SHOTS / f"{size}-{name}.jpg", full_page=full_page, quality=82)


def open_case(page, url, case_id):
    page.goto(f"{url}/#{case_id}")
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")


def model_call(seconds, tokens_in, tokens_out):
    return {"seconds": seconds, "input_token_count": tokens_in, "output_token_count": tokens_out}


def run(coroutine):
    """Runs the app's async code on its own thread: Playwright keeps an event loop running on this one."""
    with ThreadPoolExecutor(1) as other:
        return other.submit(asyncio.run, coroutine).result()


class Clock:
    """The time each step is logged at, moved on by each recorded agent's own seconds."""

    def __init__(self):
        self.now = datetime.now(timezone.utc)  # after the policyholder's answer, as in a real run

    def pass_(self, seconds):
        self.now += timedelta(seconds=seconds)


class Recorded:
    """The coordinator, evidence agent and policyholder assistant, repeating one recorded run."""

    model, version = "gpt-6-luna", "recorded"

    def __init__(self, clock, evidence_seconds, evidence_tokens, choices, stop, message=None):
        self.clock, self.choices, self.stop, self.message = clock, choices, stop, message
        self.evidence_seconds, self.evidence_tokens = evidence_seconds, evidence_tokens

    async def run(self, briefing, implementations, calls):  # the coordinator
        for tool, seconds, tokens, arguments in self.choices:
            calls.append(model_call(seconds, *tokens))
            self.clock.pass_(seconds)
            await implementations[tool](**arguments)
        words, seconds, tokens = self.stop
        calls.append(model_call(seconds, *tokens))
        self.clock.pass_(seconds)
        return words

    async def read(self, claim):  # the evidence agent
        reading = await RecordedAgent().read(claim)
        self.clock.pass_(self.evidence_seconds)
        reading.seconds = self.evidence_seconds
        reading.usage = dict(zip(("input_token_count", "output_token_count"), self.evidence_tokens))
        return reading

    async def write(self, what, case):  # the policyholder assistant
        self.clock.pass_(3.6)
        return Written(self.message, {"model": self.model, "seconds": 3.6, "cost_usd": 0.00004, "outcome": "Answered"})


def work(store, monkeypatch, case_id, **recorded):
    clock = Clock()
    monkeypatch.setattr(claim_run, "_now", lambda: clock.now.isoformat(timespec="seconds"))
    agents = Recorded(clock, **recorded)
    run(claim_run.work_claim(case_id, store, team.Team(agents, agents, agents)))


def complete(claims, store, monkeypatch):
    confirm(claims, store, COMPLETE)
    work(
        store, monkeypatch, COMPLETE, evidence_seconds=9.3, evidence_tokens=(3600, 560),
        choices=[("ask_evidence_agent", 3.7, (1200, 100), {"reason": (
            "Pictures from above, policyholder photos, and the submitted estimate have not yet been read, and the "
            "checklist needs evidence for storm cause, estimate review, and suspicious-content review.")})],
        stop=("The evidence review established the storm damage and estimate, and nothing looks wrong. The claim is "
              "ready for a human adjuster's decision.", 2.5, (300, 40)),
    )


def asks(claims, store, monkeypatch):
    confirm(claims, store, ASKS)
    work(
        store, monkeypatch, ASKS, evidence_seconds=5.9, evidence_tokens=(3600, 300),
        choices=[
            ("ask_evidence_agent", 1.9, (1200, 120), {"reason": (
                "Photos from above, the policyholder's roof photo, and the repair estimate have arrived but have not "
                "been reviewed, so the evidence agent should read them to update the checklist.")}),
            ("ask_policyholder_assistant", 3.7, (400, 100), {
                "what": "clear photos showing the two cracked windows mentioned in your statement",
                "reason": "The estimate charges for window repairs, but the reviewed pictures do not show window "
                          "damage, so a photo is needed to document those items."}),
        ],
        stop=("I stopped because the estimate includes window repairs that aren't shown in the reviewed photos. The "
              "claim is waiting for the policyholder to send clear photos of the two cracked windows.",
              2.3, (300, 40)),
        message="Please send clear photos of the two cracked windows you mentioned in your statement; they'll help "
                "us document the damage from Hurricane Calista.",
    )


def marisol(client_url, page, store, claims):
    """Marisol answers on her phone, and the evidence agent reads her claim."""
    page.request.post(f"{client_url}/api/policyholder/answer", headers={"x-claimsurge-person": "policyholder"}, data={
        "damaged": True, "livable": False, "photos": ["photo_roof-from-the-back-yard", "photo_living-room-ceiling"],
    })
    run(read_claim(claims, store, Benchmarked(), store.case(MARISOL)))


def test_loading_then_an_error_with_a_way_out(page, stormed, size):
    url, _, _ = stormed
    held = []
    page.route(f"**/api/cases/{MARISOL}", held.append)
    page.goto(f"{url}/#{MARISOL}")
    expect(page.get_by_label("Loading")).to_be_visible()
    shot(page, size, "loading")

    held[0].abort()
    expect(page.get_by_role("alert")).to_contain_text(f"Case {MARISOL} couldn’t be read.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "error")

    page.unroute(f"**/api/cases/{MARISOL}")
    page.get_by_role("button", name="Try again").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Marisol Vega")


def test_a_case_with_no_claim_says_what_will_appear(page, stormed, size):
    url, _, _ = stormed
    open_case(page, url, NOT_REACHED)
    expect(page.get_by_text("will appear here once the policyholder confirms damage")).to_be_visible()
    # Nothing has happened on it but its opening.
    history = page.get_by_role("region", name="Claim history")
    expect(history.get_by_role("listitem")).to_have_count(1)
    expect(history.get_by_role("listitem")).to_contain_text("Opened the case")
    expect(history).not_to_contain_text("Agents:")
    expect(page.get_by_role("heading", name="What must be true")).to_have_count(0)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "empty")


def test_evidence_complete(page, stormed, size, monkeypatch):
    url, claims, store = stormed
    complete(claims, store, monkeypatch)
    open_case(page, url, COMPLETE)

    panel = page.locator(PANEL)
    for words in ("Ready for your decision", "Living-expense advance", "$2,400",
                  "The repair payment of $8,147 is a separate decision.", "Only you can decide."):
        expect(panel).to_contain_text(words)
    must = page.get_by_role("region", name="What must be true").get_by_role("listitem")
    expect(must).to_have_count(5)
    for row in must.all():
        expect(row).to_contain_text("Established")
    log = page.get_by_role("region", name="Claim history")
    # The case, her answer and the claim's filing come before the four steps the agents and rules logged.
    expect(log.get_by_role("listitem")).to_have_count(7)
    for words in ("Agents: 16 seconds · $0.00086", "Rules", "Coordinator", "Evidence agent",
                  "Read 2 pictures from above, 2 photos"):
        expect(log).to_contain_text(words)
    expect(page.get_by_text("Evidence complete")).to_be_visible()
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "evidence-complete")


def test_evidence_incomplete(page, stormed, size):
    url, claims, store = stormed
    marisol(url, page, store, claims)
    open_case(page, url, MARISOL)

    panel = page.locator(PANEL)
    for words in ("Living-expense advance", "$2,400", "Standard advance schedule, tier B, 14 days",
                  "estimate lines well above the price list are checked"):
        expect(panel).to_contain_text(words)
    expect(page.get_by_text("Evidence incomplete")).to_be_visible()
    must = page.get_by_role("region", name="What must be true").get_by_role("listitem")
    expect(must.nth(2)).to_contain_text("Unsure")
    expect(page.locator("figure img")).to_have_count(4)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "evidence-incomplete")
    shot(page, size, "decision-view", full_page=False)  # what the screen shows first, for the README


def test_a_log_that_asked_the_policyholder(page, stormed, size, monkeypatch):
    url, claims, store = stormed
    asks(claims, store, monkeypatch)
    open_case(page, url, ASKS)
    expect(page.locator(PANEL)).to_contain_text("Not ready yet")
    log = page.get_by_role("region", name="Claim history")
    expect(log.get_by_role("listitem")).to_have_count(9)
    for words in ("Asked the policyholder assistant for: clear photos", "Message on the case:", "I stopped because"):
        expect(log).to_contain_text(words)
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "evidence-incomplete-asked")


def test_a_simulated_answer_says_so(page, stormed, size):
    url, claims, store = stormed
    run(read_claim(claims, store, Benchmarked(), store.case(SIMULATED)))
    open_case(page, url, SIMULATED)

    expect(page.get_by_text("Simulated answer, played by the demo control.", exact=True)).to_be_visible()
    expect(page.locator(PANEL)).to_contain_text("Policy limit")
    # The case, the played answer, the claim's filing and the evidence agent's one step.
    history = page.get_by_role("region", name="Claim history")
    expect(history.get_by_role("listitem")).to_have_count(4)
    expect(history).to_contain_text("Simulated answer, played by the demo control.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "simulated-answer")


def test_a_check_with_no_answer_recommends_nothing(page, stormed, size):
    url, claims, store = stormed
    run(read_claim(claims, store, SilentAgent(), store.case(SIMULATED)))
    open_case(page, url, SIMULATED)

    panel = page.locator(PANEL)
    expect(panel).to_contain_text("Not checked")
    expect(panel).not_to_contain_text("$")
    expect(page.get_by_role("region", name="Claim history")).to_contain_text("Gave no answer.")


@pytest.mark.parametrize("case_id, words", [
    ("CS-2026-00443", ("A coverage question", "excludes wind")),
    ("CS-2026-00434", ("Not ready yet", "What caused the damage isn't established yet.")),
])
def test_the_panel_when_there_is_no_amount(page, stormed, size, case_id, words):
    url, claims, store = stormed
    run(read_claim(claims, store, Benchmarked(), store.case(case_id)))
    open_case(page, url, case_id)
    for text in words:
        expect(page.locator(PANEL)).to_contain_text(text)


def test_an_estimate_for_more_roof_than_the_home_has_says_why_asks_again_and_shows_the_source(
        page, stormed, size, monkeypatch):
    url, claims, store = stormed
    confirm(claims, store, OVERCHARGED)
    work(
        store, monkeypatch, OVERCHARGED, evidence_seconds=7.9, evidence_tokens=(3600, 430),
        choices=[("ask_evidence_agent", 3.7, (1200, 100), {"reason": (
            "The after-storm aerial and roof photos and the estimate have not yet been read, so an evidence review "
            "may establish damage and flag issues in the submitted materials.")})],
        stop=("The damage is linked to the storm and nothing looks wrong, but the estimate charges for substantially "
              "more roof area than the policy record shows. The claim is waiting for a person to obtain or review a "
              "corrected or second estimate; no amount can be recommended yet.", 4.1, (300, 40)),
    )
    open_case(page, url, OVERCHARGED)

    expect(page.locator(PANEL)).to_contain_text("The repair amount isn't established yet.")
    must = page.get_by_role("region", name="What must be true")
    expect(must).to_contain_text(
        "The estimate charges for 2,800 sq ft of roof, but the policy record puts this home’s roof at 1,500 sq ft.")
    log = page.get_by_role("region", name="Claim history")
    asked = log.get_by_role("listitem").filter(has_text="Asked for a corrected or second estimate.")
    expect(asked).to_contain_text("Rules")
    expect(asked).to_contain_text("Marked as not really sent.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "more-roof-than-the-home-has")

    must.get_by_role("button", name=re.compile("^Claims system, policy record")).first.click()
    record = page.locator(".fui-AccordionItem").filter(
        has=page.get_by_role("button", name=re.compile("^Policy record"), expanded=True))
    expect(record).to_contain_text("roof 1,500 sq ft")
    record.screenshot(path=SHOTS / f"{size}-policy-record-roof.jpg", quality=82)


def test_each_source_link_opens_its_source(page, stormed, size):
    url, claims, store = stormed
    run(read_claim(claims, store, Benchmarked(), store.case("CS-2026-00444")))
    open_case(page, url, "CS-2026-00444")
    must = page.get_by_role("region", name="What must be true")

    for link, record, shows in [
        ("Claims system, policy record", "Policy record", "Living expenses covered up to"),
        ("Storm data, Hurricane Calista", "Storm data", "The path reaches"),
        ("Repair estimate, ", "Repair estimate", "Each line at no more than the list’s high"),
        ("Message thread, ", "Messages", "this is the ClaimSurge AI assistant"),
        ("Policyholder’s statement", "Policyholder’s statement", "“"),
        ("Uploaded files", "Uploaded files", "roofer-letter.txt"),
    ]:
        must.get_by_role("button", name=re.compile(f"^{link}")).first.click()
        header = page.get_by_role("button", name=re.compile(f"^{record}"), expanded=True)
        expect(header).to_be_focused()
        expect(header.locator("svg")).to_have_css("transition-duration", "0s")  # reduced motion is on
        expect(page.locator(".fui-AccordionItem").filter(has=header)).to_contain_text(shows)

    assert page.evaluate(DESIGN_PROBLEMS) == []
    shot(page, size, "sources-open")

    must.get_by_role("button", name=re.compile("^Aerial pair")).first.click()
    expect(page.locator("#record-pictures")).to_be_focused()
