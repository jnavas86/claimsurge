"""Capability 2: the policyholder's messages and answer, with in-memory stores. No model, no Azure, no cost."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import policyholder
from app.main import create_app
from app.store import checks, working_store
from tests.fake_cosmos import fake_claims_system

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
