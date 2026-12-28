"""Capability 5: each claim's two labels, the adjuster's queue, and the supervisor's demo control that fills it.
Made-up agent answers, in-memory stores. No model, no Azure, no cost."""

import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from app import claim_run, demo_answers, sample_data
from app.agents import team
from app.api.cases import agent_team
from app.checklist_run import fill_checklist
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_checklist import ROOF_AND_INSIDE, Reader, findings
from tests.fast.test_claim_run import EVIDENCE, Assistant, Coordinator
from tests.sample_answers import confirm

MARISOL, NOT_REACHED = "CS-2026-00417", "CS-2026-00433"
AS_MARISOL = {"x-claimsurge-person": "policyholder"}


@pytest.fixture
def stormed(tmp_path):
    claims, _ = fake_claims_system()
    store = working_store.in_memory()
    with TestClient(create_app(True, tmp_path, claims, store), headers={"x-claimsurge-person": "adjuster"}) as client:
        client.post("/api/storm")
        yield client, claims, store


def use(client, reader):
    """Puts the agents in place: a coordinator that has the claim read, and `reader` as the evidence agent."""
    agents = None if reader is None else team.Team(Coordinator(EVIDENCE), reader, Assistant())
    client.app.dependency_overrides[agent_team] = lambda: agents


def control(client) -> dict:
    return client.get("/api/demo/sample-answers").json()


def next_claim(client, after=""):
    return client.post("/api/demo/sample-answers", params={"after": after}).json()["claim"]


def run_control(client) -> list[dict]:
    """Presses the demo control as the screen does: one claim a request until none is left."""
    worked, after = [], ""
    while claim := next_claim(client, after):
        worked.append(claim)
        after = claim["case_id"]
    return worked


def answer_as_marisol(client):
    reply = client.post("/api/policyholder/answer", json={"damaged": True, "livable": False}, headers=AS_MARISOL)
    assert reply.status_code == 200
    for _ in range(200):
        if not client.get("/api/policyholder", headers=AS_MARISOL).json()["case"]["working"]:
            return
        time.sleep(0.01)
    raise AssertionError("the agents didn't stop")


@pytest.mark.parametrize(
    "claim_id, seen, urgency, evidence, ready",
    [
        ("CS-2026-00432", findings("destroyed"), "Destroyed", "Complete", "policy_limit"),
        (MARISOL, findings(parts=ROOF_AND_INSIDE), "Unlivable", "Incomplete", "advance"),
        ("CS-2026-00443", findings("minor", parts={"roof": True}), "Standard", "Complete", "adjuster_review"),
        ("CS-2026-00439", findings("none", parts={"fence": True, "screen enclosure": True}, others=["fence"]),
         "Standard", "Complete", "full"),
        ("CS-2026-00434", findings("destroyed"), "Destroyed", "Incomplete", "none"),
        ("CS-2026-00441", findings("none"), "Standard", "Incomplete", "none"),
    ],
)
def test_a_filled_checklist_carries_both_labels_and_what_is_ready(stormed, claim_id, seen, urgency, evidence, ready):
    _, claims, store = stormed
    confirm(claims, store, claim_id)

    result = asyncio.run(fill_checklist(claim_id, store, Reader(seen)))

    assert result["labels"] == {"urgency": urgency, "evidence": evidence}
    assert result["ready_for_decision"] == ready


def test_the_queue_puts_the_most_urgent_claims_ready_to_decide_first(stormed):
    client, claims, store = stormed
    for claim_id, seen in [
        ("CS-2026-00438", findings("minor", parts={"roof": True, "gutters": True})),  # standard, ready
        ("CS-2026-00445", findings("minor", parts={"roof": True})),  # standard, ready
        (MARISOL, findings(parts=ROOF_AND_INSIDE)),  # unlivable, its advance ready
        ("CS-2026-00434", findings("destroyed")),  # destroyed, nothing ready
        ("CS-2026-00432", findings("destroyed")),  # destroyed, ready
    ]:
        confirm(claims, store, claim_id)
        asyncio.run(fill_checklist(claim_id, store, Reader(seen)))
    confirm(claims, store, "CS-2026-00436")  # filed, not checked yet
    waiting_longer = store.case("CS-2026-00445")
    waiting_longer["answer"]["at"] = "2026-10-08T00:00:00+00:00"
    store.save_case(waiting_longer)

    queue = client.get("/api/cases").json()

    assert [(line["case_id"], line["group"], line["urgency"]) for line in queue[:7]] == [
        ("CS-2026-00432", "ready", "Destroyed"),
        (MARISOL, "ready", "Unlivable"),
        ("CS-2026-00445", "ready", "Standard"),
        ("CS-2026-00438", "ready", "Standard"),
        ("CS-2026-00434", "not_ready", "Destroyed"),
        ("CS-2026-00436", "unchecked", None),
        (NOT_REACHED, "no_claim", None),
    ]
    assert len(queue) == 20 and {line["group"] for line in queue[6:]} == {"no_claim"}  # Dana's claims
    opened = client.get(f"/api/cases/{MARISOL}").json()
    assert (opened["urgency"], opened["evidence"]) == ("Unlivable", "Incomplete")


def test_the_demo_control_answers_for_the_other_sample_policyholders_and_checks_each_claim(stormed):
    client, claims, store = stormed
    use(client, Reader(findings(parts=ROOF_AND_INSIDE)))
    before = control(client)
    assert (before["connected"], before["to_play"], before["to_do"], before["not_reached"]) == (True, 18, 18, 1)

    worked = run_control(client)

    ids = sorted(claim["case_id"] for claim in worked)
    assert len(set(ids)) == len(ids) == 18 and MARISOL not in ids and NOT_REACHED not in ids
    assert all(claim["answered"] for claim in worked)
    filed = claims.claims()
    assert sorted(claim["claim_id"] for claim in filed) == ids
    assert all(claim["description"].startswith("Simulated answer (demo).") for claim in filed)
    assert all(store.case(case_id)["answer"]["simulated"] for case_id in ids)
    assert store.case(MARISOL).get("answer") is None and store.case(NOT_REACHED).get("answer") is None
    after = control(client)
    # For each claim: the coordinator's two model calls and the evidence agent's one, all counted.
    assert (after["to_do"], after["checked"]) == (0, 18) and after["cost_usd"] == pytest.approx(18 * 3 * 0.00015)
    assert run_control(client) == [], "a second press did something again"


def test_the_demo_control_works_claims_side_by_side(stormed):
    client, _, _ = stormed

    class Slow(Reader):
        at_once = most = 0

        async def read(self, claim):
            self.at_once += 1
            self.most = max(self.most, self.at_once)
            await asyncio.sleep(0.02)
            self.at_once -= 1
            return await super().read(claim)

    reader = Slow(findings(parts=ROOF_AND_INSIDE))
    use(client, reader)

    assert len(run_control(client)) == 18
    assert reader.most == demo_answers.AT_ONCE == 4 and len(reader.files) == 18


def test_marisols_answer_starts_the_agents_and_her_claim_isnt_left_to_the_control(stormed):
    client, _, store = stormed
    use(client, Reader(findings(parts=ROOF_AND_INSIDE)))

    answer_as_marisol(client)

    assert claim_run.read_already(store.case(MARISOL)) and "simulated" not in store.case(MARISOL)["answer"]
    assert (control(client)["to_play"], control(client)["to_do"]) == (18, 18)


def test_the_control_checks_her_claim_without_marking_it_when_the_agents_gave_no_answer(stormed):
    client, claims, store = stormed
    use(client, Reader(None, error="TimeoutError: made up"))
    answer_as_marisol(client)
    assert (control(client)["to_play"], control(client)["to_do"]) == (18, 19)

    use(client, Reader(findings(parts=ROOF_AND_INSIDE)))
    worked = {claim["case_id"]: claim["answered"] for claim in run_control(client)}

    assert worked[MARISOL] and len(worked) == 19
    assert "simulated" not in store.case(MARISOL)["answer"]
    [hers] = [claim for claim in claims.claims() if claim["claim_id"] == MARISOL]
    assert not hers["description"].startswith("Simulated")


def test_a_claim_without_an_answer_from_the_agent_is_checked_again_on_the_next_press(stormed):
    client, _, _ = stormed
    use(client, Reader(None, error="TimeoutError: made up"))
    first = next_claim(client)
    assert first["answered"] is False
    assert next_claim(client, first["case_id"])["case_id"] != first["case_id"], "it kept retrying the same claim"
    line = next(line for line in client.get("/api/cases").json() if line["case_id"] == first["case_id"])
    assert (line["group"], line["urgency"]) == ("unchecked", None)

    use(client, Reader(findings(parts=ROOF_AND_INSIDE)))
    again = {claim["case_id"]: claim["answered"] for claim in run_control(client)}

    assert again[first["case_id"]] is True


def test_a_reset_while_the_agent_is_working_ends_the_run_quietly(stormed):
    client, claims, store = stormed

    class ResetMeanwhile(Reader):
        async def read(self, claim):
            sample_data.restore(claims, store)
            return await super().read(claim)

    use(client, ResetMeanwhile(findings()))

    assert next_claim(client) is None
    assert store.cases() == [] and claims.claims() == []


def test_reset_stops_the_agents_so_nothing_is_written_afterwards(stormed):
    client, claims, store = stormed

    class Never(Reader):
        async def read(self, claim):
            await asyncio.sleep(60)

    use(client, Never(None))
    client.post("/api/policyholder/answer", json={"damaged": True, "livable": False}, headers=AS_MARISOL)
    assert client.app.state.work.busy(MARISOL)

    assert client.post("/api/reset").status_code == 204

    assert not client.app.state.work.busy(MARISOL)
    assert store.cases() == [] and claims.claims() == []


def test_a_later_run_doesnt_read_again_what_the_demo_control_had_read(stormed):
    client, _, store = stormed
    case_id = "CS-2026-00432"
    use(client, Reader(findings("destroyed")))
    assert case_id in [claim["case_id"] for claim in run_control(client)]

    class Watching(Coordinator):
        async def run(self, briefing, implementations, calls):
            self.labels = store.case(case_id)["checklist"]["labels"]  # as the coordinator's run starts
            return await super().run(briefing, implementations, calls)

    coordinator, again = Watching(EVIDENCE), Reader(findings("none"))
    asyncio.run(claim_run.work_claim(case_id, store, team.Team(coordinator, again, None)))

    assert again.files == [], "the coordinator read the claim again"
    assert coordinator.labels == {"urgency": "Destroyed", "evidence": "Complete"}
    assert store.case(case_id)["checklist"]["labels"] == coordinator.labels


def test_without_the_agents_the_control_says_so_and_changes_nothing(stormed):
    client, claims, _ = stormed
    use(client, None)
    assert control(client)["connected"] is False
    assert client.post("/api/demo/sample-answers").status_code == 503
    assert claims.claims() == []
