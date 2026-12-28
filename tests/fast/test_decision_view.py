"""Capability 6, first criterion: what the decision view reads about one claim. Made-up agent answers, in-memory
stores. No model, no Azure, no cost."""

import asyncio
import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import claim_run
from app.agents import team
from app.api.cases import agent_team
from app.checklist_run import fill_checklist
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_checklist import ROOF_AND_INSIDE, Reader, findings
from tests.fast.test_claim_run import ASK, EVIDENCE, Assistant, Coordinator
from tests.held import Gate, held
from tests.sample_answers import confirm

MARISOL = "CS-2026-00417"  # an estimate with two lines well above the price list
WINDOW_MISSING = "CS-2026-00440"  # the estimate charges for a window


@pytest.fixture
def stormed(tmp_path):
    claims, _ = fake_claims_system()
    store = working_store.in_memory()
    with TestClient(create_app(True, tmp_path, claims, store)) as client:
        client.headers["x-claimsurge-person"] = "adjuster"  # as the screens say who is asking
        client.post("/api/storm")
        yield client, claims, store


def read(client, case_id):
    return client.get(f"/api/cases/{case_id}").json()


def test_a_claims_records_come_with_it_only_once_damage_is_confirmed(stormed):
    client, claims, store = stormed
    before = read(client, MARISOL)
    assert (before["statement"], before["estimate"], before["uploads"], before["photos"]) == (None, None, [], [])
    assert (before["status"], before["group"]) == ("open", "no_claim")

    confirm(claims, store, MARISOL)
    after = read(client, MARISOL)

    assert after["statement"].startswith("Most of the roof is gone")
    lines = after["estimate"]["lines"]
    assert len(lines) == 12 and [line["code"] for line in lines if line["well_above"]] == ["RF-SHNG", "RF-DECK"]
    assert [photo["label"] for photo in after["photos"]] == ["Roof from the back yard", "Living room ceiling"]


def test_only_the_photos_the_policyholder_sent_are_served(stormed):
    client, *_ = stormed
    sent = {"damaged": True, "livable": False, "photos": ["photo_roof-from-the-back-yard"]}
    client.post("/api/policyholder/answer", json=sent, headers={"x-claimsurge-person": "policyholder"})
    [photo] = read(client, MARISOL)["photos"]

    reply = client.get(f"{photo['url']}&width=344", headers={"x-claimsurge-person": ""})  # as an <img> asks

    assert reply.headers["cache-control"] == "private, max-age=31536000, immutable"
    assert Image.open(io.BytesIO(reply.content)).size == (344, 344)
    for not_sent in (f"{MARISOL}/photos/photo_living-room-ceiling", "CS-2026-00432/photos/photo_front-of-the-home"):
        assert client.get(f"/api/cases/{not_sent}?width=344").status_code == 404, not_sent


def test_the_coordinators_log_reads_as_steps_in_plain_words(stormed):
    client, claims, store = stormed
    confirm(claims, store, WINDOW_MISSING)
    coordinator = Coordinator(EVIDENCE, ASK, words="Waiting for the window photos.")
    reader = Reader(findings("minor", parts={"roof": True, "windows": False}))
    asyncio.run(claim_run.work_claim(WINDOW_MISSING, store, team.Team(coordinator, reader, Assistant())))

    steps = read(client, WINDOW_MISSING)["steps"]

    assert [step["who"] for step in steps] == [
        "Rules", "Coordinator", "Evidence agent", "Coordinator", "Policyholder assistant", "Coordinator",
    ]
    assert [step["decided_by"] for step in steps] == ["rule", "agent", "agent", "agent", "agent", "agent"]
    assert (steps[1]["what"], steps[1]["why"]) == (
        "Asked the evidence agent.", "Made-up reason for ask_evidence_agent.",
    )
    assert steps[2]["what"].startswith("Read 2 pictures from above, ")
    assert steps[2]["what"].endswith("for the checklist. The house: minor damage.")
    assert steps[3]["what"] == "Asked the policyholder assistant for: A photo of the window."
    assert steps[3]["why"].startswith("Made-up reason")
    assert steps[4]["what"] == 'Message on the case: "Please send a photo of the window."'
    assert (steps[5]["what"], steps[5]["why"]) == ("Stopped.", "Waiting for the window photos.")


def test_a_failed_read_and_a_stop_with_no_words_say_so_without_the_error(stormed):
    client, claims, store = stormed
    confirm(claims, store, MARISOL)
    agents = team.Team(Coordinator(EVIDENCE, words=""), Reader(None, error="TimeoutError: made up"), None)
    asyncio.run(claim_run.work_claim(MARISOL, store, agents))

    said = [step["what"] for step in read(client, MARISOL)["steps"]]

    assert "Gave no answer." in said and "Stopped." in said
    assert not any("TimeoutError" in what for what in said)


def test_a_later_run_is_timed_from_its_own_start(stormed, monkeypatch):
    client, claims, store = stormed
    confirm(claims, store, MARISOL)
    asyncio.run(fill_checklist(MARISOL, store, Reader(findings(parts=ROOF_AND_INSIDE))))
    times = iter(["2030-01-01T10:00:00+00:00", "2030-01-01T10:00:07+00:00"])
    monkeypatch.setattr(claim_run, "_now", lambda: next(times))
    asyncio.run(claim_run.work_claim(MARISOL, store, team.Team(Coordinator(), None, None)))

    steps = read(client, MARISOL)["steps"]

    assert [(step["who"], step["after_s"]) for step in steps] == [
        ("Evidence agent", 0), ("Rules", 0), ("Coordinator", 7),
    ]
    assert steps[0]["decided_by"] == "rule"  # no coordinator asked for this read, so code decided it
    assert steps[0]["run"] != steps[1]["run"] == steps[2]["run"]
    assert steps[0]["what"] == (
        "Read 2 pictures from above, 2 photos, the statement and the estimate for the checklist. "
        "The house: major damage."
    )


def test_the_adjuster_follows_each_step_as_it_happens(stormed):
    client, _, store = stormed
    gate = Gate()
    agents = team.Team(
        held(gate, Coordinator(EVIDENCE, ASK), "run"),
        held(gate, Reader(findings("minor", parts={"roof": True, "windows": False})), "read"),
        held(gate, Assistant(), "write"),
    )
    client.app.dependency_overrides[agent_team] = lambda: agents
    progress_of = f"/api/cases/{WINDOW_MISSING}/progress"

    def progress(after):
        return client.get(progress_of, params={"after": after}).json()

    client.post("/api/policyholder/answer", json={"damaged": True, "livable": True, "photos": ["photo_roof"]},
                headers={"x-claimsurge-person": "policyholder-lucia"}).raise_for_status()
    seen = []
    for number, (who, what) in enumerate([
        ("Coordinator", "Choosing the next step…"),
        ("Evidence agent", "Reading 2 pictures from above, 1 photo, the statement and the estimate…"),
        ("Policyholder assistant", "Writing a message to the policyholder…"),
    ]):
        gate.reached()
        if not number:  # opening the claim mid-run shows what's happening at once
            opened = read(client, WINDOW_MISSING)
            assert (opened["working"], opened["now"]) == (True, {"who": who, "what": what})
            opens = len(store.access_log())
        reply = progress(len(seen))
        assert (reply["working"], reply["now"]) == (True, {"who": who, "what": what})
        assert reply["count"] == len(seen) + len(reply["steps"])
        seen += reply["steps"]
        gate.release()
    for _ in range(500):
        if not (reply := progress(len(seen)))["working"]:
            break
        time.sleep(0.01)
    seen += reply["steps"]

    assert reply["now"] is None
    assert [(step["who"], step["decided_by"]) for step in seen] == [
        ("Rules", "rule"), ("Coordinator", "agent"), ("Evidence agent", "agent"), ("Coordinator", "agent"),
        ("Policyholder assistant", "agent"), ("Coordinator", "agent"),
    ]
    assert seen[0]["why"] == "The policyholder confirmed damage."
    assert seen == read(client, WINDOW_MISSING)["steps"]
    assert len(store.access_log()) == opens + 1, "following the steps was logged as opening the claim again"
    assert client.get(progress_of, headers={"x-claimsurge-person": "policyholder-lucia"}).status_code == 403
