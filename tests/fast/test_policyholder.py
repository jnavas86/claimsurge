"""Capabilities 2 and 4: the policyholder's messages, answer and requested photos, with in-memory stores. Made-up agent
answers. No model, no Azure, no cost."""

import io
import json
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import claim_run, policyholder, sample_data
from app.agents import team
from app.api.cases import agent_team
from app.main import create_app
from app.store import checks, working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_checklist import Reader, findings
from tests.fast.test_claim_run import Assistant

CASE = "CS-2026-00417"  # Marisol Vega's, the demo's policyholder
PHOTOS = ["photo_roof-from-the-back-yard", "photo_living-room-ceiling"]
MARISOL = {"x-claimsurge-person": "policyholder"}
DANA = {"x-claimsurge-person": "adjuster"}


@pytest.fixture
def demo(tmp_path):
    claims, database = fake_claims_system()
    store = working_store.in_memory()
    with TestClient(create_app(True, tmp_path, claims, store), headers=MARISOL) as client:
        yield client, claims, database, store


@pytest.fixture
def stormed(demo):
    demo[0].post("/api/storm")
    return demo


def writes(database):
    return sum(container.writes for container in database.containers.values())


def text(message):
    return " ".join([*message["paragraphs"], message.get("reach", "")])


def assert_from_the_assistant(message):
    """Every message says it comes from an AI assistant, says why, offers a person, and names the adjuster."""
    said = text(message)
    assert message["from"] == "assistant" and "AI assistant" in said
    assert any(why in said for why in ("because", "Because")), "it doesn't say why"
    assert message["phone"] == "(941) 555-0100" and message["phone"] in message["reach"]
    assert "Renee Okafor, Florida adjuster license DEMO-0001" in said


def test_before_the_storm_there_is_no_message(demo):
    client, *_ = demo
    assert client.get("/api/policyholder").json() == {"case": None}
    assert client.post("/api/policyholder/answer", json={"damaged": False}).status_code == 404


def test_loading_the_storm_sends_each_policyholder_a_message_and_records_first_contact(stormed):
    client, _, _, store = stormed
    cases = store.cases()
    assert len(cases) == 129
    for case in cases:
        [message] = case["messages"]
        assert case["first_contact_at"] == message["at"] == case["opened_at"]
        assert message["link"] == case["case_id"]
        assert case["policy"]["address"] in text(message), "it isn't about their own home"
        assert_from_the_assistant(message)

    mine = client.get("/api/policyholder").json()["case"]
    assert (mine["case_id"], mine["address"], mine["answer"]) == (CASE, "1184 Heron Bay Drive", None)
    assert "Open the link" in text(mine["messages"][0])


def test_the_policyholder_sees_the_pictures_of_their_own_home_and_their_photos(stormed):
    client, *_ = stormed
    mine = client.get("/api/policyholder").json()["case"]
    assert [picture["name"] for picture in mine["pictures"]] == ["aerial_before", "aerial_after"]
    assert [photo["name"] for photo in mine["sample_photos"]] == PHOTOS
    for picture in mine["pictures"] + mine["sample_photos"]:
        reply = client.get(f"{picture['url']}&width=344")
        image = Image.open(io.BytesIO(reply.content))
        assert image.size == (344, 344) and b"AI-generated" in image.info["comment"]
    assert client.get("/api/policyholder/photos/photo_kitchen-ceiling?width=344").status_code == 404


def test_confirming_damage_files_the_claim_and_says_what_happens_next(stormed):
    client, claims, _, _ = stormed
    reply = client.post("/api/policyholder/answer", json={"damaged": True, "livable": False, "photos": PHOTOS})

    [claim] = claims.claims()
    assert (claim["claim_id"], claim["policy_id"], claim["loss_date"]) == (CASE, policyholder.POLICY_ID, "2026-10-08")
    assert "can't be lived in" in claim["description"] and "Living room ceiling" in claim["description"]
    assert claim["decisions"] == claim["payment_requests"] == []
    mine = reply.json()["case"]
    assert [photo["name"] for photo in mine["answer"]["photos"]] == PHOTOS
    said, next_steps = mine["messages"][1:]
    assert said["from"] == "policyholder" and "I added 2 photos." in said["paragraphs"]
    assert_from_the_assistant(next_steps)
    assert f"filed claim {CASE}" in text(next_steps) and "Next," in text(next_steps)

    listed = {line["case_id"]: line["status"] for line in client.get("/api/cases", headers=DANA).json()}
    assert listed[CASE] == "filed" and list(listed.values()).count("open") == 19
    assert client.post("/api/policyholder/answer", json={"damaged": False}).status_code == 409
    assert len(claims.claims()) == 1


def test_no_damage_closes_the_case_and_writes_nothing_to_the_claims_system(stormed):
    client, claims, database, store = stormed
    written = writes(database)

    mine = client.post("/api/policyholder/answer", json={"damaged": False, "photos": PHOTOS}).json()["case"]

    assert writes(database) == written and claims.claims() == []
    assert mine["answer"]["photos"] == []
    closing = mine["messages"][-1]
    assert_from_the_assistant(closing)
    assert "No claim was filed." in text(closing)
    assert policyholder.status(store.case(CASE)) == "closed"
    client.post("/api/storm")  # loading again neither reopens the case nor sends another message
    assert len(store.case(CASE)["messages"]) == 3


@pytest.mark.parametrize(
    "answer",
    [
        {"damaged": True},  # whether the home can be lived in is missing
        {"damaged": True, "livable": True, "photos": ["photo_kitchen-ceiling"]},  # another home's photo
        {"damaged": True, "livable": True, "photos": ["../policies"]},
    ],
)
def test_an_incomplete_or_wrong_answer_files_nothing(stormed, answer):
    client, claims, _, store = stormed
    assert client.post("/api/policyholder/answer", json=answer).status_code == 422
    assert claims.claims() == [] and store.case(CASE).get("answer") is None


def test_an_answer_saved_late_is_not_filed_twice(stormed):
    """A claim filed by a try that stopped before saving the case doesn't block the next try."""
    client, claims, _, _ = stormed
    claims.file_claim(CASE, policy_id=policyholder.POLICY_ID, loss_date="2026-10-08", description="Earlier try")
    assert client.post("/api/policyholder/answer", json={"damaged": True, "livable": True}).status_code == 200
    assert [claim["claim_id"] for claim in claims.claims()] == [CASE]


def test_reset_brings_back_the_state_before_the_storm(stormed):
    client, claims, _, _ = stormed
    client.post("/api/policyholder/answer", json={"damaged": True, "livable": False})
    client.post("/api/reset")
    assert claims.claims() == []
    assert client.get("/api/policyholder").json() == {"case": None}


def test_the_in_memory_stores_pass_the_policyholder_check(demo):
    _, claims, _, store = demo
    checks.check_policyholder_answers(store, claims)
    assert store.cases() == [] and claims.claims() == [], "the check left records behind"


# Capability 4: an agent asks for a missing photo, and the checklist updates when it arrives.


class Coordinator:
    """Chooses as the published coordinator did on CS-2026-00440 (docs/evaluation/coordinator.md): it has what arrived
    read, then asks for the window photos while no picture shows the windows damaged."""

    model, version = "gpt-6-luna", "1"

    async def run(self, briefing, implementations, calls):
        heard = await implementations["ask_evidence_agent"](reason="Something arrived that hasn't been read.")
        if "No picture shows damage to the windows" in heard:
            await implementations["ask_policyholder_assistant"](what="The two cracked windows.", reason="Not shown.")
        return "Stopped."


class SeesTheWindowsOncePhotographed(Reader):
    statuses_while_reading = []

    def watch(self, store):
        self.store = store
        return self

    async def read(self, claim):
        checklist_now = self.store.case(claim.claim_id)["checklist"]
        self.statuses_while_reading.append([c["status"] for c in checklist_now["conditions"]])
        windows = any("window" in photo.name for photo in claim.photos)
        self.answer = findings("minor", parts={"roof": True, "windows": windows})
        return await super().read(claim)


LUCIA = {"x-claimsurge-person": "policyholder-lucia"}
LUCIAS = "CS-2026-00440"
WINDOWS = ["photo_front-side-window", "photo_back-side-window"]


@pytest.fixture
def agents(stormed):
    client, _, _, store = stormed
    reader = SeesTheWindowsOncePhotographed(None).watch(store)
    reader.statuses_while_reading = []
    team_ = team.Team(Coordinator(), reader, Assistant())
    client.app.dependency_overrides[agent_team] = lambda: team_
    return team_


def settled(client, person=LUCIA):
    """The phone view once the agents have stopped."""
    for _ in range(200):
        mine = client.get("/api/policyholder", headers=person).json()["case"]
        if not mine["working"]:
            return mine
        time.sleep(0.01)
    raise AssertionError("the agents didn't stop")


def file_lucias_claim(client):
    sent = {"damaged": True, "livable": True, "photos": ["photo_roof"]}
    assert client.post("/api/policyholder/answer", json=sent, headers=LUCIA).json()["case"]["working"]
    return settled(client)


def test_other_photos_still_come_first_and_the_new_estimate_is_asked_after_without_a_photo_upload(stormed, agents):
    client, _, _, store = stormed
    case = store.case(LUCIAS)
    case["policy"]["roof_sqft"] = 400  # made up for this check: her estimate charges for 500 sq ft of shingles
    store.save_case(case)

    mine = file_lucias_claim(client)
    assert mine["request"]["text"] == "Please send a photo of the window."  # no picture shows the windows yet
    assert policyholder.estimate_request(store.case(LUCIAS)) is None

    client.post("/api/policyholder/photos", json={"photos": WINDOWS}, headers=LUCIA)
    mine = settled(client)

    assert "500 sq ft of roof" in mine["messages"][-1]["paragraphs"][1] and mine["request"] is None


def test_the_requested_photos_update_the_checklist_without_anyone_asking(stormed, agents):
    client, _, _, store = stormed
    mine = file_lucias_claim(client)
    assert mine["request"]["text"] == "Please send a photo of the window."
    assert [photo["name"] for photo in mine["request"]["photos"]] == WINDOWS
    assert store.case(LUCIAS)["checklist"]["recommended_amount"] is None

    reply = client.post("/api/policyholder/photos", json={"photos": WINDOWS}, headers=LUCIA)
    mine = settled(client)

    assert reply.json()["case"]["working"] and mine["request"] is None
    assert mine["messages"][-1]["paragraphs"] == ["I added 2 photos."]
    assert [photo["name"] for photo in mine["messages"][-1]["photos"]] == WINDOWS
    case = store.case(LUCIAS)
    expected = json.loads((sample_data.DATA / "benchmark-expected.json").read_text(encoding="utf-8"))
    after = next(c for c in expected["claims"] if c["claim_id"] == LUCIAS)["after_requested_photos"]
    result = case["checklist"]
    assert {c["id"]: c["status"] for c in result["conditions"]} == after["conditions"]
    assert result["recommended_amount"] == after["recommended_amount"] == 2721
    assert result["labels"] == {"urgency": after["urgency"], "evidence": after["evidence"]}
    started = [entry["started_by"] for entry in case["agent_log"] if entry.get("started_by")]
    assert started == ["The policyholder confirmed damage.", "The requested photos arrived."]
    assert claim_run.specialist_calls(case) == 3 and len([m for m in case["messages"] if m.get("asks_for")]) == 1
    # While the photos were being read, the first reading still counted.
    assert agents.evidence.statuses_while_reading[1] == ["established", "established", "unsure", "established",
                                                         "established"]


def test_the_phone_waits_for_the_agents_without_opening_the_claim_again(stormed, agents):
    client, _, _, store = stormed
    file_lucias_claim(client)
    opened = len(store.access_log())

    assert client.get("/api/policyholder/working", headers=LUCIA).json() == {"working": False}
    assert client.get("/api/policyholder/working", headers=DANA).status_code == 403

    assert [entry["who"] for entry in store.access_log()[opened:]] == ["Dana Whitfield"], "only the refusal"


def test_only_the_policyholder_who_was_asked_can_send_photos_and_only_ones_not_sent_yet(stormed, agents):
    client, _, _, _ = stormed
    asked = file_lucias_claim(client)

    def send(person, photos=WINDOWS):
        return client.post("/api/policyholder/photos", json={"photos": photos}, headers=person).status_code

    assert send(MARISOL) == 409, "Marisol's own claim has no request"
    assert send(DANA) == 403
    assert send(LUCIA, ["photo_roof"]) == 422 and send(LUCIA, []) == 422
    # Each sees only her own pictures and photos.
    theirs = asked["pictures"][0]["url"].replace("as=policyholder-lucia", "as=policyholder")
    assert client.get(f"{theirs}&width=344", headers={"x-claimsurge-person": ""}).status_code == 403
    for shown in asked["pictures"] + asked["request"]["photos"]:
        assert client.get(f"{shown['url']}&width=344", headers={"x-claimsurge-person": ""}).status_code == 200
    assert send(LUCIA) == 200
    settled(client)
    assert send(LUCIA) == 409, "the request has been answered"
