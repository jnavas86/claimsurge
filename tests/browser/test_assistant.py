"""Asks the adjuster's assistant about a claim from the decision view, at desktop and phone size, and takes screenshots:
answers with their source links, an offered action, the working and error states, and what came back after it asked the
policyholder. Scripted stand-ins answer, so no model is called; the tools they call are the app's own.

Build the screens first (scripts\\check.ps1 does). Run:
    .venv\\Scripts\\python.exe -m pytest tests\\browser\\test_assistant.py
"""

import threading
import time

import pytest
import uvicorn
from playwright.sync_api import expect

from app import cases, model_use, sample_data
from app.agents import team
from app.agents.adjuster_assistant import Part, Reply
from app.agents.policyholder_assistant import Written
from app.api.cases import agent_team
from app.checklist_run import fill_checklist
from app.findings import Photo
from app.main import create_app
from app.store import working_store
from tests.browser.test_decision_view import Benchmarked, model_call, open_case, run, shot
from tests.browser.test_shell import (  # noqa: F401 (the fixtures)
    DESIGN_PROBLEMS, SHOTS, ScriptedCoordinator, browser, free_port, page, size,
)
from tests.fake_cosmos import fake_claims_system
from tests.held import Gate
from tests.sample_answers import confirm

MARISOL = "CS-2026-00417"
LUCIA_CASE = "CS-2026-00440"
LUCIA = {"x-claimsurge-person": "policyholder-lucia"}
NORTH = "Ask her for a photo of the north side of the roof."
WINDOWS = "Ask her for photos of the two cracked windows."

# The answers to each question: the tools read or used first, the kind of reply, its parts and the action it offers.
ANSWERS = {
    "Does her policy cover living expenses?": (
        [("read_policy", {})], "answered",
        [("Yes. Coverage D pays additional living expense up to $48,000 while the home can’t be lived in.",
          "Policy record")], None),
    "Which estimate lines are above the price list?": (
        [("read_evidence", {})], "answered",
        [("Two lines are well above it: the shingles at $882 a square, against a high of $420, and the roof decking "
          "at $200 a sheet, against $105.", "Price list")], None),
    "Has she had a prior roof claim?": (
        [("read_policy", {}), ("read_messages", {})], "not_in_records",
        [("I don’t have that. This claim’s records hold no loss history. I can ask Marisol about it.", None)],
        "Ask her about earlier roof claims"),
    NORTH: (
        [("ask_policyholder", {"what": "A photo of the north side of the roof."})], "done",
        [("I asked Marisol for a photo of the north side of the roof. She can reply with a photo or by phone.",
          "Message thread")], None),
    WINDOWS: (
        [("ask_policyholder", {"what": "Photos of the two cracked windows."})], "done",
        [("I asked Lucia for photos of the two cracked windows. A reply can take hours.", "Message thread")], None),
    "Ask Lucia for a photo": (
        [("ask_policyholder", {"what": "A photo of the two cracked windows."})], "done",
        [("I asked Lucia for a photo. A reply can take hours.", "Message thread")], None),
}


class Answering:
    """The adjuster assistant, answering as ANSWERS says after calling the app's own tools. `gate` holds it, so the
    working state can be checked. A question not in ANSWERS gets no answer."""

    model, version = "gpt-6-luna", "recorded"

    def __init__(self):
        self.gate, self.asked = None, []

    async def run(self, message, implementations, calls):
        question = message.rsplit("now asks:\n", 1)[1]
        self.asked.append(question)
        if self.gate:
            await self.gate.hold()
        if question not in ANSWERS:
            raise TimeoutError("made up")
        tools, kind, parts, offer = ANSWERS[question]
        calls.append(model_call(1.2, 1600, 60))
        for name, arguments in tools:
            await implementations[name](**arguments)
        calls.append(model_call(1.4, 3400, 130))
        return Reply(kind=kind, parts=[Part(text=text, source=source) for text, source in parts],
                     offer=offer).model_dump_json()


class Writer:
    """The policyholder assistant's words for each thing asked."""

    async def write(self, what, case):
        words = (
            "Please send a clear photo of the north side of your roof. It helps us check the whole roof."
            if "north" in what else
            "Please send clear photos of the two cracked windows you mentioned. They’ll help document the damage."
        )
        return Written(words, {"model": "gpt-6-luna", "seconds": 1.0, "cost_usd": 0.00004, "outcome": "Answered"})


class Reading(Benchmarked):
    """The evidence agent as in the benchmark, except that once window photos have arrived it sees the windows."""

    async def read(self, claim):
        reading = await super().read(claim)
        windows = [photo for photo in claim.photos if "window" in photo.name]
        if windows:
            found = reading.findings
            found.estimate_parts = [
                part.model_copy(update={"shown": True, "seen": "The window photos show cracked glass."})
                if part.part == "windows" else part
                for part in found.estimate_parts
            ]
            found.photos += [Photo(name=photo.label.split('"')[1], seen="A cracked window.", inside_the_home=False,
                                   shows_storm_damage=True) for photo in windows]
        return reading


@pytest.fixture
def chat():
    """The app with the two claims filed and checked, on a free port, and the stand-in assistant."""
    claims, _ = fake_claims_system()
    sample_data.load(claims)
    store = working_store.in_memory()
    cases.open_cases(claims, store)
    for case_id in (MARISOL, LUCIA_CASE):
        confirm(claims, store, case_id)
        run(fill_checklist(case_id, store, Benchmarked()))
    assistant = Answering()
    app = create_app(True, claims=claims, store=store)
    assistant.app = app  # so a check can bring the day's limit on model use
    agents = team.Team(ScriptedCoordinator(), Reading(), Writer(), assistant)
    app.dependency_overrides[agent_team] = lambda: agents
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port}", store, assistant
    server.should_exit = True
    thread.join()


def box(page):
    return page.get_by_role("region", name="Ask the assistant")


def question_field(page):
    return box(page).get_by_role("textbox", name="Ask a question or give an instruction")


def ask(page, question):
    question_field(page).fill(question)
    question_field(page).press("Enter")


def conversation_shot(page, size, name):
    """The question box and conversation, with a margin so a focus ring isn't cut off."""
    page.mouse.move(0, 0)
    clip = box(page).evaluate("""e => { const r = e.getBoundingClientRect();
        return { x: r.x + scrollX - 8, y: r.y + scrollY - 8, width: r.width + 16, height: r.height + 16 }; }""")
    page.screenshot(path=SHOTS / f"{size}-{name}.jpg", quality=82, full_page=True, clip=clip)


def test_answers_name_their_source_and_an_action_shows_in_the_log(page, chat, size):
    url, store, assistant = chat
    open_case(page, url, MARISOL)
    conversation = box(page).get_by_role("log", name="Conversation")
    expect(box(page)).to_contain_text("It can’t approve, deny or pay.")
    assert page.evaluate(DESIGN_PROBLEMS) == []

    assistant.gate = Gate()
    ask(page, "Does her policy cover living expenses?")
    assistant.gate.reached()
    expect(conversation).to_contain_text("Reading the claim…")
    expect(box(page).get_by_role("button", name="Send")).to_have_attribute("aria-disabled", "true")
    conversation_shot(page, size, "conversation-working")
    assistant.gate.release()
    assistant.gate = None
    expect(conversation).to_contain_text("Coverage D pays additional living expense up to $48,000")
    expect(question_field(page)).to_be_focused()

    conversation.get_by_role("button", name="Claims system, policy record →").click()
    expect(page.locator("#record-policy")).to_contain_text("Living expenses covered up to")

    ask(page, "Which estimate lines are above the price list?")
    expect(conversation).to_contain_text("roof decking")
    ask(page, "Has she had a prior roof claim?")
    offer = conversation.get_by_role("button", name="Ask her about earlier roof claims")
    expect(offer).to_be_visible()

    ask(page, NORTH)
    expect(conversation).to_contain_text("I asked Marisol for a photo of the north side")
    expect(offer).to_be_hidden()  # an offer goes once something else is asked
    log = page.get_by_role("region", name="Claim history")
    expect(log).to_contain_text("Asked the assistant: “Ask her for a photo of the north side of the roof.”")
    expect(log).to_contain_text("Why: Dana Whitfield asked: “Ask her for a photo of the north side of the roof.”")
    expect(log).to_contain_text("Asked the policyholder assistant for: A photo of the north side of the roof.")
    conversation.get_by_role("button", name="Message thread").last.click()
    expect(page.locator("#record-messages")).to_contain_text("north side of your roof")

    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    conversation_shot(page, size, "conversation")
    shot(page, size, "decision-view")


def test_a_starter_question_is_sent_and_each_shows_only_when_it_fits(page, chat, size):
    url, _, assistant = chat
    open_case(page, url, LUCIA_CASE)
    starter = lambda name: box(page).get_by_role("button", name=name, exact=True)
    expect(starter("What is still missing?")).to_be_visible()
    expect(starter("Why this amount?")).to_have_count(0)  # no amount yet: the windows aren't shown
    assert page.evaluate(DESIGN_PROBLEMS) == []
    conversation_shot(page, size, "assistant-before-asking")

    starter("Ask Lucia for a photo").click()

    expect(box(page)).to_contain_text("I asked Lucia for a photo.")
    assert assistant.asked == ["Ask Lucia for a photo"]
    expect(starter("Ask Lucia for a photo")).to_have_count(0)  # that message is unanswered
    expect(starter("What is still missing?")).to_be_visible()  # the others stay once the conversation starts

    open_case(page, url, MARISOL)
    expect(starter("Why this amount?")).to_be_visible()
    expect(starter("Ask Marisol for a photo")).to_be_visible()
    question_field(page).fill("Is her estimate")
    starter("Why this amount?").click()
    expect(box(page)).to_contain_text("The assistant gave no answer.")  # no stand-in answer for it
    expect(question_field(page)).to_have_value("Is her estimate")  # what she was typing is still there


def test_the_offered_action_is_sent_as_the_next_instruction(page, chat, size):
    url, _, assistant = chat
    open_case(page, url, MARISOL)
    ask(page, "Has she had a prior roof claim?")

    box(page).get_by_role("button", name="Ask her about earlier roof claims").click()

    expect(box(page)).to_contain_text("The assistant gave no answer.")  # no stand-in answer for it
    assert assistant.asked == ["Has she had a prior roof claim?", "Ask her about earlier roof claims"]


def test_what_she_sent_is_reported_back(page, chat, size):
    url, _, _ = chat
    open_case(page, url, LUCIA_CASE)
    ask(page, WINDOWS)
    expect(box(page)).to_contain_text("I asked Lucia for photos")

    sent = page.request.post(f"{url}/api/policyholder/photos", headers=LUCIA,
                             data={"photos": ["photo_front-side-window", "photo_back-side-window"]})
    assert sent.ok, sent.text()
    expect(box(page)).to_contain_text("Lucia sent “Front side window” and “Back side window”.", timeout=15000)
    expect(box(page)).to_contain_text("“The amount is right” is now established.", timeout=15000)
    expect(page.locator("section[aria-labelledby=decision-title]")).to_contain_text("Repair payment")
    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth)")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    conversation_shot(page, size, "conversation-reported-back")


def test_at_the_days_limit_the_box_says_the_agents_have_stopped(page, chat, size):
    url, _, assistant = chat
    open_case(page, url, MARISOL)
    assistant.app.state.model_use.add(model_use.DAILY_LIMIT_USD)

    ask(page, "Does her policy cover living expenses?")

    stopped = ("The AI agents have stopped for today: this demo spends at most $0.50 a day on AI models. They start "
               "again at midnight UTC.")
    expect(box(page)).to_contain_text(stopped)
    expect(question_field(page)).to_have_count(0)
    expect(box(page)).not_to_contain_text("gave no answer")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    conversation_shot(page, size, "conversation-stopped")

    page.reload()  # the claim says so as soon as it opens
    expect(box(page)).to_contain_text(stopped)
    assert assistant.asked == []


def test_no_answer_says_so_with_a_way_out(page, chat, size):
    url, _, assistant = chat
    open_case(page, url, MARISOL)

    ask(page, "Something the stand-in can't answer")
    expect(box(page)).to_contain_text("The assistant gave no answer.")
    assert page.evaluate(DESIGN_PROBLEMS) == []
    conversation_shot(page, size, "conversation-no-answer")
    box(page).get_by_role("button", name="Ask again").click()

    expect(box(page).get_by_role("button", name="Ask again")).to_be_visible()
    assert len(assistant.asked) == 2
