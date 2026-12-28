"""Task 18, the demo safeguards: the daily limit on model use (capability 11) and the claims the same agents prepared
earlier (capability 4, last criterion). Made-up agent answers, or the real Agent Framework with a scripted stand-in
for the model service. In-memory stores. No model, no Azure, no cost.
"""

import asyncio
import json
import time
from datetime import timedelta
from functools import partial

import pytest
from agent_framework.foundry import FoundryAgent
from azure.identity import AzureDeveloperCliCredential
from fastapi.testclient import TestClient

from app import checklist, claim_run, model_use, prepared, sample_data
from app.agents import publish, team
from app.agents.coordinator import Coordinator as PublishedCoordinator
from app.api.cases import agent_team
from app.claim_file import claim_file
from app.findings import Findings
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_access import DANA, NOT_HERS, RENEE, Clock, acting_as
from tests.fast.test_checklist import ROOF_AND_INSIDE, findings
from tests.fast.test_claim_run import (
    ALL_ESTABLISHED, EVIDENCE, WINDOW_MISSING, Assistant, Coordinator, Reader, Service, chosen, status,
    thought_then_call, work, world,  # noqa: F401 (the fixture)
)

MARISOL, DESTROYED = "CS-2026-00417", "CS-2026-00432"
AS_MARISOL = acting_as("policyholder")


@pytest.fixture
def demo(tmp_path):
    claims, _ = fake_claims_system()
    store, clock = working_store.in_memory(), Clock()
    with TestClient(create_app(True, tmp_path, claims, store, now=clock), headers=RENEE) as client:
        client.post("/api/storm")
        yield client, claims, store, clock


def agents(client, reader, coordinator=None):
    crew = team.Team(coordinator or Coordinator(EVIDENCE), reader, Assistant())
    client.app.dependency_overrides[agent_team] = lambda: crew
    return crew


def settle(client, case_id):
    for _ in range(200):
        if not client.app.state.work.busy(case_id):
            return
        time.sleep(0.01)
    raise AssertionError("the agents didn't stop")


# The daily limit on model use.


def test_each_model_call_is_counted_and_none_is_made_past_the_limit(world, monkeypatch):  # noqa: F811
    _, store = world
    service = Service(thought_then_call(1, EVIDENCE, reason="Nothing has been read."))
    monkeypatch.setattr(publish, "published_version", lambda *_: "1")
    monkeypatch.setattr(publish, "FoundryAgent", partial(FoundryAgent, project_client=service))
    coordinator = PublishedCoordinator("https://made-up.example", "gpt-6-luna", AzureDeveloperCliCredential())
    use = model_use.ModelUse(None, Clock(), limit_usd=0.0001)  # less than one call costs
    reader = Reader(findings(parts=ROOF_AND_INSIDE))
    token = model_use.current.set(use)
    try:
        steps = work(store, WINDOW_MISSING, coordinator, reader)
    finally:
        model_use.current.reset(token)

    assert len(service.requests) == 1, "a second call left after the limit"
    assert use.spent_today() == steps[1]["cost_usd"] == 0.00015
    assert chosen(steps) == [("rules", "read_records"), ("coordinator", EVIDENCE), ("rules", "refuse")]
    assert steps[-1]["reason"] == model_use.STOPPED and reader.calls == 0
    # What wasn't read is left to read another day, never guessed.
    assert status(store, WINDOW_MISSING, "amount_is_right") != "unsure"
    assert claim_run.needs_work(store.case(WINDOW_MISSING))


def test_a_limit_crossed_by_the_coordinators_last_call_still_says_why_the_claim_is_unread(world):  # noqa: F811
    _, store = world

    class Spends(Coordinator):
        async def run(self, briefing, implementations, calls):
            model_use.current.get().add(1)  # its own call reached the limit, and it asked for nothing
            return await super().run(briefing, implementations, calls)

    token = model_use.current.set(model_use.ModelUse(None, Clock()))
    try:
        steps = work(store, ALL_ESTABLISHED, Spends(), Reader())
    finally:
        model_use.current.reset(token)

    assert chosen(steps) == [("rules", "read_records"), ("coordinator", "stop"), ("rules", "stop")]
    assert steps[-1]["reason"] == model_use.STOPPED and claim_run.needs_work(store.case(ALL_ESTABLISHED))


def test_at_the_days_limit_the_agents_stop_and_the_screens_say_why(demo):
    client, claims, store, _ = demo
    reader = Reader(findings(parts=ROOF_AND_INSIDE))
    agents(client, reader)
    assert "x-claimsurge-model-limit" not in client.get("/api/storm").headers
    client.app.state.model_use.add(model_use.DAILY_LIMIT_USD)

    assert client.get("/api/storm").headers["x-claimsurge-model-limit"] == "0.50"
    assert client.get("/api/demo/sample-answers").json()["limit_reached"] is True
    refused = client.post("/api/demo/sample-answers")
    assert (refused.status_code, refused.json()["detail"]) == (429, model_use.STOPPED)
    assert claims.claims() == [], "the demo control played an answer"

    # The policyholder's confirmation still files her claim. Only the agents wait.
    sent = {"damaged": True, "livable": False, "photos": ["photo_living-room-ceiling"]}
    assert client.post("/api/policyholder/answer", json=sent, headers=AS_MARISOL).status_code == 200
    settle(client, MARISOL)
    assert [claim["claim_id"] for claim in claims.claims()] == [MARISOL] and reader.calls == 0
    [step] = store.case(MARISOL)["agent_log"]
    assert (step["agent"], step["reason"], step["cost_usd"]) == ("rules", model_use.STOPPED, 0)
    shown = client.get(f"/api/cases/{MARISOL}", headers=DANA).json()
    assert shown["steps"][-1]["what"] == model_use.STOPPED and shown["now"] is None


def test_reset_keeps_the_days_total_and_a_new_day_starts_at_zero(demo):
    client, _, store, clock = demo
    use = client.app.state.model_use
    use.add(model_use.DAILY_LIMIT_USD)

    client.post("/api/reset")

    # Read from the store, as after a restart.
    assert model_use.ModelUse(store, clock).spent_today() == model_use.DAILY_LIMIT_USD
    clock.now += timedelta(days=1)
    assert not use.reached() and "x-claimsurge-model-limit" not in client.get("/api/storm").headers


# Claims prepared earlier.


@pytest.fixture
def prepared_claim(monkeypatch):
    """A claim prepared as the script does it, with made-up agents, in place of the shipped file."""
    crew = team.Team(Coordinator(EVIDENCE), Reader(findings("destroyed")), Assistant())
    claim = asyncio.run(prepared.work_before_demo(DESTROYED, crew))
    monkeypatch.setattr(prepared, "prepared", lambda: {DESTROYED: claim})
    return claim


def line(client, case_id):
    return next(line for line in client.get("/api/cases", headers=DANA).json() if line["case_id"] == case_id)


def test_a_claim_prepared_earlier_opens_ready_to_decide_and_is_labeled(prepared_claim, demo):
    client, claims, store, _ = demo
    offered = line(client, DESTROYED)
    assert offered["prepared_version"] == {"urgency": "Destroyed", "waiting": [{"kind": "limit", "amount": 290000}]}
    assert offered["prepared_earlier"] is None and line(client, MARISOL)["prepared_version"] is None

    assert client.post(f"/api/cases/{DESTROYED}/prepared", headers=DANA).status_code == 204

    opened = line(client, DESTROYED)
    assert (opened["group"], opened["prepared_earlier"]) == ("ready", prepared_claim["prepared_at"])
    assert opened["simulated"] and opened["prepared_version"] is None
    [filed] = claims.claims()
    assert filed["claim_id"] == DESTROYED and filed["description"].startswith("Prepared earlier (demo). Simulated")
    case = client.get(f"/api/cases/{DESTROYED}", headers=DANA).json()
    assert case["prepared_earlier"] and case["opened_at"] == store.case(DESTROYED)["opened_at"]
    assert [step["who"] for step in case["steps"]] == [
        "Rules", "Coordinator", "Evidence agent", "Coordinator"], "their steps aren't shown"
    assert not claim_run.needs_work(store.case(DESTROYED)), "the demo control would read it again"
    decision = {"kind": "limit", "action": "approve", "amount": 290000}
    assert client.post(f"/api/cases/{DESTROYED}/decisions", json=decision, headers=DANA).status_code == 204
    assert client.post(f"/api/cases/{DESTROYED}/prepared", headers=DANA).status_code == 204, "it's there already"
    assert store.case(DESTROYED)["prepared_earlier"] == prepared_claim["prepared_at"]


def test_a_claim_with_its_own_work_keeps_it(prepared_claim, demo):
    client, claims, store, _ = demo
    agents(client, Reader(findings(parts=ROOF_AND_INSIDE)))
    client.post("/api/demo/sample-answers")
    for case_id in [case["case_id"] for case in store.cases()]:
        settle(client, case_id)
    assert store.case(DESTROYED)["answer"]

    assert line(client, DESTROYED)["prepared_version"] is None
    reply = client.post(f"/api/cases/{DESTROYED}/prepared", headers=DANA)

    assert reply.status_code == 409 and "work of its own" in reply.json()["detail"]
    assert "prepared_earlier" not in store.case(DESTROYED)


def test_a_claim_the_agents_couldnt_check_takes_the_prepared_work(prepared_claim, demo):
    """The failed run of capability 4: the claim is filed, and the agents gave no answer."""
    client, claims, store, _ = demo
    agents(client, Reader(None, None), Coordinator(EVIDENCE, EVIDENCE))
    client.post("/api/demo/sample-answers")
    for case in store.cases():
        settle(client, case["case_id"])
    assert line(client, DESTROYED)["group"] == "unchecked"
    filed = len(claims.claims())

    assert client.post(f"/api/cases/{DESTROYED}/prepared", headers=DANA).status_code == 204

    assert line(client, DESTROYED)["group"] == "ready" and len(claims.claims()) == filed


@pytest.mark.parametrize("who, case_id", [(AS_MARISOL, DESTROYED), (RENEE, DESTROYED), (DANA, NOT_HERS)])
def test_only_the_assigned_adjuster_opens_a_prepared_claim(prepared_claim, demo, who, case_id):
    client, claims, store, _ = demo

    assert client.post(f"/api/cases/{case_id}/prepared", headers=who).status_code == 403
    assert claims.claims() == [] and "prepared_earlier" not in store.case(case_id)


# The file that ships with the app.


def test_the_shipped_prepared_claims_are_current_and_ready_to_decide(demo):
    """Fails when the checklist rules or the made-up data change after the claims were prepared. Then run
    scripts\\prepare_claims.py again. None of the claims has a phone view."""
    _, _, store, _ = demo
    shipped = json.loads(prepared.PREPARED.read_text(encoding="utf-8"))
    assert "Made-up data" in shipped["note"] and shipped["claims"]
    for saved in shipped["claims"]:
        case = prepared.with_work(store.case(saved["case_id"]))
        reading = next(e for e in reversed(case["agent_log"]) if e["agent"] == "evidence" and e.get("findings"))
        result = checklist.build(claim_file(case), Findings.model_validate(reading["findings"]), "")
        assert case["checklist"] == result, f"{saved['case_id']} is out of date"
        assert result["ready_for_decision"] != "none" and not claim_run.needs_work(case)
        assert saved["case_id"] != MARISOL and saved["case_id"] in sample_data.claim_numbers().values()
        assert all(e.get("agent_version") for e in case["agent_log"] if e["agent"] != "rules")
