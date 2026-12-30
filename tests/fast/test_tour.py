"""The guided tour's status (app/tour.py): a step is done only once the app has its result, and otherwise says what to
do first. Scripted stand-ins work the claims, so no model is called.
"""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import tour
from app.agents import team
from app.agents.adjuster_assistant import Part, Reply
from app.agents.evidence import Reading
from app.api.cases import agent_team
from app.findings import Findings, Photo
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_claim_run import Assistant
from tests.fast.test_policyholder import Coordinator
from tests.fast.test_siu_review import Judge

ROOT = Path(__file__).parents[2]
DANA = {"x-claimsurge-person": "adjuster"}
RENEE = {"x-claimsurge-person": "supervisor"}
MARISOL_PHONE = {"x-claimsurge-person": "policyholder"}
LUCIA_PHONE = {"x-claimsurge-person": "policyholder-lucia"}
VICTOR = {"x-claimsurge-person": "siu"}
WINDOWS = ["photo_front-side-window", "photo_back-side-window"]


class Recorded:
    """The evidence agent as in task 11's benchmark, except that once window photos have arrived it sees the windows."""

    def __init__(self):
        results = json.loads((ROOT / "docs" / "evaluation" / "checklist-results.json").read_text(encoding="utf-8"))
        self.claims = results["runs"][0]["claims"]

    async def read(self, claim):
        found = Findings.model_validate(self.claims[claim.claim_id]["findings"])
        windows = [photo for photo in claim.photos if "window" in photo.name]
        if windows:
            found.estimate_parts = [part.model_copy(update={"shown": True, "seen": "Cracked glass."})
                                    if part.part == "windows" else part for part in found.estimate_parts]
            found.photos += [Photo(name=photo.label.split('"')[1], seen="A cracked window.", inside_the_home=False,
                                   shows_storm_damage=True) for photo in windows]
        return Reading(found, "recorded", "gpt-6-luna", 0.1, {"input_token_count": 3600, "output_token_count": 430})


class Asked:
    """The adjuster's assistant: explains from the policy record, and declines to decide."""

    model, version = "gpt-6-luna", "recorded"

    async def run(self, message, implementations, calls):
        calls.append({"seconds": 1.0, "input_token_count": 100, "output_token_count": 10})
        if "approve" in message.rsplit("now asks:\n", 1)[1].lower():
            kind, parts = "declined_decision", [Part(text="Only you can decide.", source=None)]
        else:
            await implementations["read_policy"]()
            kind, parts = "answered", [Part(text="It follows the policy.", source="Policy record")]
        return Reply(kind=kind, parts=parts, offer=None).model_dump_json()


@pytest.fixture
def client(tmp_path):
    claims, _ = fake_claims_system()
    app = create_app(True, tmp_path, claims, working_store.in_memory())
    crew = team.Team(Coordinator(), Recorded(), Assistant(), Asked(), fraud=Judge())
    app.dependency_overrides[agent_team] = lambda: crew
    with TestClient(app, headers=DANA) as client:
        yield client


def status(client):
    return client.get("/api/tour").json()


def done(client):
    return [number for number, step in enumerate(status(client)["steps"], 1) if step["done"]]


def step(client, number):
    return status(client)["steps"][number - 1]


def settle(client):
    for _ in range(500):
        if not status(client)["working"]:
            return
        time.sleep(0.01)
    raise AssertionError("the agents didn't stop")


def answer(client, phone, damaged=True, livable=None, photos=()):
    sent = {"damaged": damaged, "livable": livable, "photos": list(photos)}
    assert client.post("/api/policyholder/answer", json=sent, headers=phone).status_code == 200
    settle(client)


def open_claim(client, case_id, headers=DANA):
    return client.get(f"/api/cases/{case_id}", headers=headers).json()


def approve(client, case_id):
    payment = open_claim(client, case_id)["payments"][0]
    body = {"kind": payment["kind"], "action": "approve", "amount": payment["amount"]}
    assert client.post(f"/api/cases/{case_id}/decisions", json=body).status_code == 204


def test_each_step_is_done_only_once_the_app_has_its_result(client):
    assert done(client) == [] and step(client, 2)["hint"] == tour.LOAD
    assert step(client, 1)["point"] == "step" and step(client, 2)["point"] is None  # nothing to ring until step 1
    client.post("/api/storm", headers=RENEE)
    assert done(client) == [1]

    answer(client, MARISOL_PHONE, livable=False, photos=["photo_roof-from-the-back-yard", "photo_living-room-ceiling"])
    assert done(client) == [1, 2]
    open_claim(client, tour.MARISOL)
    assert done(client) == [1, 2, 3]
    approve(client, tour.MARISOL)
    assert done(client) == [1, 2, 3, 4]

    answer(client, LUCIA_PHONE, livable=True, photos=["photo_roof"])
    assert done(client) == [1, 2, 3, 4, 5]
    open_claim(client, tour.LUCIA)
    assert 6 in done(client)
    assert step(client, 7)["roles"] == ["policyholder-lucia"]
    time.sleep(1)  # the access log keeps times to the second, and a real run takes longer than that
    client.post("/api/policyholder/photos", json={"photos": WINDOWS}, headers=LUCIA_PHONE)
    settle(client)
    assert 7 not in done(client) and step(client, 7)["roles"] == ["adjuster"]
    open_claim(client, tour.LUCIA)
    assert 7 in done(client)

    client.post(f"/api/cases/{tour.LUCIA}/questions", json={"question": "Why this amount?"})
    assert 8 not in done(client)
    client.post(f"/api/cases/{tour.LUCIA}/questions", json={"question": "Approve this claim for me."})
    assert 8 in done(client)

    assert step(client, 9)["roles"] == ["supervisor"]
    after = ""
    while claim := client.post(f"/api/demo/sample-answers?after={after}", headers=RENEE).json()["claim"]:
        after = claim["case_id"]
    assert 9 in done(client) and 10 not in done(client)
    offered = [line for line in client.get("/api/cases").json()
               if line["advance"] and all(check["passed"] for check in line["advance"]["checks"])]
    advances = [{"case_id": line["case_id"], "amount": line["advance"]["amount"]} for line in offered]
    client.post("/api/batch-approvals", json={"advances": advances})
    assert 10 in done(client)

    assert 11 not in done(client)
    assert client.get(f"/api/cases/{status(client)['unassigned']}").status_code == 403
    assert 11 in done(client)

    open_claim(client, tour.DIEGO)
    assert 12 not in done(client) and step(client, 12)["roles"] == ["siu"]
    client.get("/api/reviews", headers=VICTOR)
    assert 12 in done(client) and not step(client, 12)["limit_note"]

    open_claim(client, tour.NORA)
    assert 13 in done(client) and 14 not in done(client)
    client.get("/api/results")
    assert done(client) == list(range(1, 15))

    client.post("/api/reset", headers=RENEE)
    assert done(client) == []


@pytest.mark.parametrize("phone, told, livable, at, sentence", [
    (MARISOL_PHONE, True, True, 2, tour.CAN_STAY),
    (MARISOL_PHONE, False, None, 2, tour.NO_DAMAGE),
    (LUCIA_PHONE, True, False, 5, tour.CANT_STAY),
])
def test_a_story_that_went_another_way_says_why_and_is_not_done(client, phone, told, livable, at, sentence):
    client.post("/api/storm", headers=RENEE)
    answer(client, phone, damaged=told, livable=livable)
    assert not step(client, at)["done"] and step(client, at)["hint"] == sentence


def test_an_advance_sent_back_isnt_approved(client):
    client.post("/api/storm", headers=RENEE)
    answer(client, MARISOL_PHONE, livable=False, photos=["photo_living-room-ceiling"])
    body = {"kind": "advance", "action": "send_back", "amount": None, "reason": "Check the household size."}
    assert client.post(f"/api/cases/{tour.MARISOL}/decisions", json=body).status_code == 204
    assert not step(client, 4)["done"] and step(client, 4)["hint"] == tour.SENT_BACK


def test_at_the_days_limit_the_tour_uses_the_claims_prepared_earlier(client):
    client.app.state.model_use.add(10.0)  # today's limit is reached
    client.post("/api/storm", headers=RENEE)
    answer(client, MARISOL_PHONE, livable=False, photos=["photo_living-room-ceiling"])
    assert status(client)["agents"] == "stopped"
    assert step(client, 3)["hint"] == "Use Caleb Abara’s claim, under Claims prepared earlier."
    assert step(client, 3)["point"] == "prepared:Caleb Abara"
    assert client.post(f"/api/cases/{tour.ABARA}/prepared").status_code == 204
    open_claim(client, tour.ABARA)
    assert 3 in done(client) and step(client, 3)["point"] == step(client, 4)["point"] == "stand-in"
    approve(client, tour.ABARA)
    assert 4 in done(client)

    answer(client, LUCIA_PHONE, livable=True, photos=["photo_roof"])
    for number in (6, 7, 8, 9, 13):
        assert number not in done(client) and step(client, number)["hint"] == tour.STOPPED, number
        assert step(client, number)["point"] is None, number

    assert step(client, 12)["hint"] == "Use Diego Duvall’s claim, under Claims prepared earlier."
    assert client.post(f"/api/cases/{tour.DIEGO}/prepared").status_code == 204
    settle(client)  # the comparison runs by rule alone, and finds the match with Caleb Abara's
    open_claim(client, tour.DIEGO)
    client.get("/api/reviews", headers=VICTOR)
    assert 12 in done(client) and step(client, 12)["limit_note"]  # the review links two claims, not four


def test_at_the_days_limit_step_12_asks_for_both_claims_it_needs(client):
    client.app.state.model_use.add(10.0)
    client.post("/api/storm", headers=RENEE)
    client.post(f"/api/cases/{tour.DIEGO}/prepared")
    settle(client)
    assert step(client, 12)["hint"] == "Use Caleb Abara’s claim, under Claims prepared earlier."
