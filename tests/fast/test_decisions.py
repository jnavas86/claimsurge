"""Capability 6 (criteria 2 to 5) and capability 12: the assigned adjuster approves, changes the amount or sends a
payment back. The decision and its documents reach the claims system through the connector, and approved and paid are
read from nowhere else. Made-up agent answers, in-memory stores. No model, no Azure, no cost.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import access, claim_run, demo_answers, sample_data
from app.agents import team
from app.checklist_run import fill_checklist
from app.connector import APPROVED, ClaimsSystemError
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_access import DANA, Clock, acting_as
from tests.fast.test_checklist import ROOF_AND_INSIDE, Reader, findings
from tests.fast.test_claim_run import ASK, EVIDENCE, Assistant, Coordinator, source
from tests.sample_answers import confirm, read_claim

ROOT = Path(__file__).parents[2]
APP = ROOT / "app"
MARISOL = "CS-2026-00417"  # unlivable: her advance is ready, her repair isn't
OWEN = "CS-2026-00435"  # unlivable: the advance and the repair are both ready
BELOW_DEDUCTIBLE = "CS-2026-00439"
NOTHING_SEEN = "CS-2026-00441"  # the policyholder reports damage and the pictures from above show none
COVERAGE = "CS-2026-00443"  # the policy excludes wind


@pytest.fixture
def demo(tmp_path):
    claims, _ = fake_claims_system()
    store, clock = working_store.in_memory(), Clock()
    with TestClient(create_app(True, tmp_path, claims, store, now=clock)) as client:
        client.post("/api/storm", headers=DANA)
        yield client, claims, store, clock


def ready(demo, case_id, seen=None):
    """The policyholder confirms, and the claim is checked with the evidence agent answering `seen`."""
    _, claims, store, _ = demo
    confirm(claims, store, case_id)
    asyncio.run(fill_checklist(case_id, store, Reader(seen or findings(parts=ROOF_AND_INSIDE))))


def decide(client, case_id, kind, action, amount=None, reason="", headers=DANA, params=None):
    body = {"kind": kind, "action": action, "amount": amount, "reason": reason}
    return client.post(f"/api/cases/{case_id}/decisions", json=body, headers=headers, params=params)


def view(client, case_id):
    return client.get(f"/api/cases/{case_id}", headers=DANA).json()


def states(client, case_id):
    return {payment["kind"]: (payment["amount"], payment["state"]) for payment in view(client, case_id)["payments"]}


def group(client, case_id):
    return next(line for line in client.get("/api/cases", headers=DANA).json() if line["case_id"] == case_id)["group"]


def on_file(client, case_id):
    """The claim as the claims system's own list shows it."""
    [claim] = [c for c in client.get("/api/claims-system/claims").json() if c["claim_id"] == case_id]
    return claim


def written(client, case_id):
    """The decisions and payment requests on the claim in the claims system."""
    claim = on_file(client, case_id)
    return ([(d["kind"], d["outcome"], d["amount"], d["decided_by"]) for d in claim["decisions"]],
            [p["amount"] for p in claim["payment_requests"]])


def test_an_approval_reaches_the_claims_system_with_its_documents_and_a_payment_request(demo):
    client = demo[0]
    ready(demo, MARISOL)
    assert states(client, MARISOL) == {"advance": (2400, "waiting")}

    assert decide(client, MARISOL, "advance", "approve", 2400).status_code == 204

    assert written(client, MARISOL) == ([("advance", "approved", 2400, "Dana Whitfield")], [2400])
    documents = on_file(client, MARISOL)["decisions"][0]["documents"]
    for each in ("Policy record HO-3 884120", "Policyholder’s photo: Living room ceiling",
                 "Standard living-expense advance schedule"):
        assert each in documents
    assert states(client, MARISOL) == {"advance": (2400, "approved")}
    assert view(client, MARISOL)["decisions"][0]["payment_requested"]
    # The history shows when the claim was filed and the payment requested, as the claims system recorded them.
    shown, claim = view(client, MARISOL), on_file(client, MARISOL)
    assert shown["filed_at"] == claim["filed_at"]
    assert shown["decisions"][0]["payment_requested_at"] == claim["payment_requests"][0]["requested_at"]
    assert group(client, MARISOL) == "not_ready"  # her repair is still open


def test_a_home_that_cant_be_lived_in_gets_the_advance_and_the_repair_as_two_decisions(demo):
    client = demo[0]
    ready(demo, OWEN)
    assert states(client, OWEN) == {"advance": (2400, "waiting"), "repair": (8147, "waiting")}
    assert written(client, OWEN) == ([], [])  # nothing moves without a decision

    assert decide(client, OWEN, "advance", "approve", 2400).status_code == 204
    assert written(client, OWEN) == ([("advance", "approved", 2400, "Dana Whitfield")], [2400])
    assert states(client, OWEN)["repair"] == (8147, "waiting")
    assert group(client, OWEN) == "ready"

    assert decide(client, OWEN, "repair", "approve", 8147).status_code == 204
    assert written(client, OWEN)[1] == [2400, 8147]
    assert "Price list" in on_file(client, OWEN)["decisions"][1]["documents"]
    assert group(client, OWEN) == "decided"


@pytest.mark.parametrize("claim_id, proposed", [
    ("CS-2026-00448", [("advance", 3000), ("repair", 14781)]),
    ("CS-2026-00450", [("advance", 3000), ("repair", 12138)]),
    ("CS-2026-00432", [("limit", 290000)]),
])
def test_each_fast_lane_proposes_its_fast_payment_and_names_the_rule(demo, claim_id, proposed):
    """The last criterion of capability 6. A destroyed home's fast payment is its limit."""
    ready(demo, claim_id, findings("destroyed" if claim_id == "CS-2026-00432" else "major",
                                   parts=ROOF_AND_INSIDE))

    payments = view(demo[0], claim_id)["payments"]

    assert [(payment["kind"], payment["amount"]) for payment in payments] == proposed
    assert ("Florida" if payments[0]["kind"] == "limit" else "can’t be lived in") in payments[0]["rule"]


def test_an_advance_waits_for_a_photo_when_nothing_shows_why_the_home_cant_be_lived_in(demo):
    ready(demo, OWEN, findings("minor", parts=ROOF_AND_INSIDE))

    found = view(demo[0], OWEN)

    assert [payment["kind"] for payment in found["payments"]] == ["repair"]
    assert "photo" in found["checklist"]["why_no_advance"]


def test_a_payment_is_approved_once_however_often_it_is_sent(demo):
    client, claims, *_ = demo
    ready(demo, OWEN)
    decide(client, OWEN, "advance", "approve", 2400)

    for again in (decide(client, OWEN, "advance", "approve", 2400),
                  decide(client, OWEN, "advance", "change", 100, "Again")):
        assert (again.status_code, again.json()["detail"]) == (409, "That payment is already approved.")
    with pytest.raises(ClaimsSystemError, match="already approved"):  # two clicks that both got past the app
        claims.record_decision(OWEN, kind="advance", outcome=APPROVED, amount=2400, adjuster="Dana Whitfield")
    assert written(client, OWEN)[1] == [2400]


def test_the_home_is_paid_once_even_when_it_is_later_read_as_destroyed(demo):
    client, _, store, _ = demo
    ready(demo, OWEN)
    decide(client, OWEN, "repair", "approve", 8147)

    asyncio.run(fill_checklist(OWEN, store, Reader(findings("destroyed"))))  # a later reading of the claim

    assert states(client, OWEN) == {"limit": (8147, "approved")}
    reply = decide(client, OWEN, "limit", "approve", 355000)
    assert (reply.status_code, reply.json()["detail"]) == (409, "That payment is already approved.")
    assert written(client, OWEN)[1] == [8147]


def test_an_approval_whose_payment_request_didnt_get_through_is_sent_again_not_approved_twice(demo, monkeypatch):
    client, claims, *_ = demo
    ready(demo, MARISOL)

    def down(*_):
        raise ClaimsSystemError("Made-up outage")

    monkeypatch.setattr(claims, "request_payment", down)
    assert decide(client, MARISOL, "advance", "change", 1800, "Ten days of hotel.").status_code == 409
    monkeypatch.undo()
    assert states(client, MARISOL) == {"advance": (1800, "unpaid")} and group(client, MARISOL) == "ready"

    assert decide(client, MARISOL, "advance", "approve", 1800).status_code == 204

    assert written(client, MARISOL) == ([("advance", "approved", 1800, "Dana Whitfield")], [1800])


def test_a_changed_amount_needs_a_reason_and_stays_within_the_policys_cover(demo):
    client = demo[0]
    ready(demo, MARISOL)  # her advance is $2,400, and her living expenses are covered up to $48,000
    cover = "Enter an amount above $0 and no more than $48,000, the policy’s cover for it."

    for amount, reason, why in [
        (1800, "  ", "Give a reason."),
        (48001, "A hotel.", cover),
        (0, "A hotel.", cover),
        (2400, "A hotel.", "That is the recommended amount. Approve it instead."),
    ]:
        reply = decide(client, MARISOL, "advance", "change", amount, reason)
        assert (reply.status_code, reply.json()["detail"]) == (422, why), amount
    assert written(client, MARISOL) == ([], [])

    assert decide(client, MARISOL, "advance", "change", 1800, "Ten days of hotel, not 14.").status_code == 204

    [decision] = on_file(client, MARISOL)["decisions"]
    assert (decision["amount"], decision["recommended_amount"], decision["reason"]) == (
        1800, 2400, "Ten days of hotel, not 14.")
    assert written(client, MARISOL)[1] == [1800]


def test_sending_back_needs_a_reason_pays_nothing_and_waits_until_the_claim_is_read_again(demo):
    client, claims, store, _ = demo
    ready(demo, MARISOL)
    assert decide(client, MARISOL, "advance", "send_back").status_code == 422

    assert decide(client, MARISOL, "advance", "send_back", reason="Show me the kitchen too.").status_code == 204

    assert written(client, MARISOL) == ([("advance", "sent back", 0, "Dana Whitfield")], [])
    assert on_file(client, MARISOL)["decisions"][0]["reason"] == "Show me the kitchen too."
    assert states(client, MARISOL) == {"advance": (2400, "sent_back")}
    assert group(client, MARISOL) == "sent_back"

    case = store.case(MARISOL)  # later, the evidence agent reads the claim again
    case["agent_log"].append({"agent": "evidence", "started_at": "2099-01-01T00:00:00+00:00", "outcome": "Answered"})
    store.save_case(case)
    assert states(client, MARISOL) == {"advance": (2400, "waiting")}
    assert decide(client, MARISOL, "advance", "approve", 2400).status_code == 204


def test_an_amount_or_a_payment_that_isnt_on_the_table_writes_nothing(demo):
    client = demo[0]
    ready(demo, MARISOL)

    changed = decide(client, MARISOL, "advance", "approve", 3000)
    assert changed.status_code == 409 and changed.json()["detail"].startswith("The recommendation changed.")
    assert decide(client, MARISOL, "repair", "approve", 8147).status_code == 409  # her repair isn't proposed

    assert written(client, MARISOL) == ([], [])


def test_a_coverage_question_can_only_be_sent_back(demo):
    client = demo[0]
    ready(demo, COVERAGE, findings("minor", parts={"roof": True}))
    assert states(client, COVERAGE) == {"coverage": (None, "waiting")}

    for action, amount in (("approve", None), ("change", 5000)):
        assert decide(client, COVERAGE, "coverage", action, amount, "Try.").status_code == 409
    assert decide(client, COVERAGE, "coverage", "send_back", reason="Check the wind exclusion.").status_code == 204

    assert written(client, COVERAGE) == ([("coverage", "sent back", 0, "Dana Whitfield")], [])


def test_a_repair_below_the_deductible_can_be_approved_and_nothing_is_paid(demo):
    client = demo[0]
    ready(demo, BELOW_DEDUCTIBLE, findings("none", parts={"fence": True, "screen enclosure": True}, others=["fence"]))
    assert states(client, BELOW_DEDUCTIBLE) == {"repair": (0, "waiting")}

    assert decide(client, BELOW_DEDUCTIBLE, "repair", "approve", 0).status_code == 204

    assert written(client, BELOW_DEDUCTIBLE) == ([("repair", "approved", 0, "Dana Whitfield")], [])
    assert group(client, BELOW_DEDUCTIBLE) == "decided"


def test_pictures_that_show_nothing_are_incomplete_and_never_a_no(demo):
    client = demo[0]
    ready(demo, NOTHING_SEEN, findings("none"))

    found = view(client, NOTHING_SEEN)

    assert (found["evidence"], found["payments"]) == ("Incomplete", [])
    assert decide(client, NOTHING_SEEN, "repair", "approve", 0).status_code == 409
    assert decide(client, NOTHING_SEEN, "repair", "deny").status_code == 422  # there is no "deny" at all
    assert written(client, NOTHING_SEEN) == ([], [])


# Only a person acting as the assigned adjuster decides.


@pytest.mark.parametrize("headers, params", [
    ({}, {"as": "adjuster"}),  # the address form that pictures use is only for reading
    ({}, None),
    # Everyone who isn't the assigned adjuster, a policyholder on her own claim included.
    *((acting_as(role["id"]), None) for role in access.ROLES if role["id"] != "adjuster"),
])
def test_only_the_assigned_adjuster_named_in_the_header_can_decide(demo, headers, params):
    client, _, store, _ = demo
    ready(demo, MARISOL)

    reply = decide(client, MARISOL, "advance", "approve", 2400, headers=headers, params=params)

    assert reply.status_code == 403
    assert written(client, MARISOL) == ([], [])
    assert store.access_log()[-1]["outcome"] == "refused"


def test_no_decision_after_the_assignment_ends(demo):
    client, _, store, clock = demo
    ready(demo, MARISOL)
    clock.now = datetime.fromisoformat(store.case(MARISOL)["opened_at"]) + access.ASSIGNED_FOR

    assert decide(client, MARISOL, "advance", "approve", 2400).status_code == 403
    assert written(client, MARISOL) == ([], [])


def test_another_website_cant_make_up_a_decision(demo):
    """A page elsewhere can make a signed-in browser send a form or a plain request, but not one with the header: that
    needs the app's permission first (a "preflight"), which the app never gives. App Service's own cross-site setting
    stays off, since it would answer for the app (learn.microsoft.com/azure/app-service/app-service-web-tutorial-rest-api)."""
    client = demo[0]
    ready(demo, MARISOL)
    body = json.dumps({"kind": "advance", "action": "approve", "amount": 2400})
    elsewhere = {"Origin": "https://made-up.example"}

    for content_type in ("text/plain", "application/x-www-form-urlencoded", None):
        headers = {**elsewhere, **({"Content-Type": content_type} if content_type else {})}
        reply = client.post(f"/api/cases/{MARISOL}/decisions?as=adjuster", content=body, headers=headers)
        assert reply.status_code == 403, content_type
    preflight = client.options(f"/api/cases/{MARISOL}/decisions", headers={
        **elsewhere, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "x-claimsurge-person",
    })

    assert not [name for name in preflight.headers if name.startswith("access-control-")]
    setup = "".join(path.read_text(encoding="utf-8") for path in (ROOT / "infra").rglob("*.bicep")).lower()
    assert "allowedorigins" not in setup and "cors" not in setup
    assert written(client, MARISOL) == ([], [])


# No agent action sets approved, denied or paid.


def test_only_the_decision_code_writes_a_decision_or_asks_for_a_payment():
    """Agents have no tool or code for either (tests\\fast\\test_claim_run.py). Here: nothing else in the app does."""
    code = [path for path in APP.rglob("*.py") if path.parent.name != "connector"]
    writers = {path.relative_to(APP).as_posix() for path in code
               if source(path)[0] & {"record_decision", "request_payment"}}
    deciders = {path.relative_to(APP).as_posix() for path in code if "decide" in source(path)[0]}
    # Only main.py puts the decision addresses, the batch's included, in the app, so no other code calls them.
    addresses = {path.relative_to(APP).as_posix() for path in code
                 if "app.api.decisions" in source(path)[1] or ("app.api" in source(path)[1]
                                                               and "decisions" in source(path)[0])}

    assert writers == {"decisions.py", "store/checks.py"}  # the setup check, on a claim of its own that it removes
    assert deciders == {"api/decisions.py"}
    assert addresses == {"main.py"}


def test_the_agents_working_every_claim_approve_and_pay_nothing(demo):
    client, claims, store, _ = demo
    reader = Reader(findings(parts=ROOF_AND_INSIDE))
    for case in store.cases():
        if demo_answers.to_play(case):
            asyncio.run(read_claim(claims, store, reader, case))
    confirm(claims, store, MARISOL)
    for case_id in sample_data.claim_numbers().values():
        crew = team.Team(Coordinator(EVIDENCE, ASK, words="Approve it and pay today."), reader,
                         Assistant("Your claim is approved."))
        asyncio.run(claim_run.work_claim(case_id, store, crew))

    filed = claims.claims()

    assert len(filed) == 19 and all(claim["decisions"] == claim["payment_requests"] == [] for claim in filed)
    listed = client.get("/api/cases", headers=DANA).json()
    assert not [line for line in listed if line["group"] == "decided" or line["approved"]]


def test_nothing_written_on_the_case_makes_it_approved(demo):
    """Agents write only to the working store. Approved and paid come from the claims system alone."""
    client, _, store, _ = demo
    ready(demo, MARISOL)
    case = store.case(MARISOL)
    case["status"] = "approved"
    case["checklist"]["payments"][0]["state"] = "approved"
    case["decisions"] = [{"kind": "advance", "outcome": APPROVED, "amount": 2400, "decided_by": "Dana Whitfield"}]
    store.save_case(case)

    found = view(client, MARISOL)

    assert (found["status"], states(client, MARISOL), found["decisions"]) == ("filed", {"advance": (2400, "waiting")}, [])
    assert group(client, MARISOL) == "ready"


# Batch approval (task 22): the advances the adjuster was shown, each approved as her own.

TWO_PEOPLE = "CS-2026-00436"  # unlivable: only the advance is ready, $1,800


def approve_batch(client, *advances, headers=DANA, params=None):
    body = {"advances": [{"case_id": case_id, "amount": amount} for case_id, amount in advances]}
    return client.post("/api/batch-approvals", json=body, headers=headers, params=params)


def offered(client, case_id):
    return next(line for line in client.get("/api/cases", headers=DANA).json() if line["case_id"] == case_id)["advance"]


def test_a_batch_approves_the_advances_shown_each_like_a_single_approval(demo):
    client, _, _, _ = demo
    for case_id in (MARISOL, OWEN, TWO_PEOPLE):
        ready(demo, case_id)
    assert [check["passed"] for check in offered(client, OWEN)["checks"]] == [True] * 6
    assert decide(client, MARISOL, "advance", "approve", 2400).status_code == 204

    reply = approve_batch(client, (OWEN, 2400))  # she removed the third

    assert reply.json() == {"approved": [OWEN]}
    assert written(client, OWEN) == ([("advance", "approved", 2400, "Dana Whitfield")], [2400])
    assert written(client, TWO_PEOPLE) == ([], [])
    assert states(client, OWEN)["repair"][1] == "waiting"  # repairs never go in a batch
    [alone], [together] = on_file(client, MARISOL)["decisions"], on_file(client, OWEN)["decisions"]
    assert alone.keys() == together.keys()
    assert alone["checks"] == together["checks"] == [
        "The policy is active", "The coverage applies", "The home is in the storm’s path",
        "The policyholder confirmed", "The amount follows the standard schedule", "No SIU review is open",
    ]


@pytest.mark.parametrize("stale", [
    (OWEN, 2400),  # approved on its own since the list was shown
    (TWO_PEOPLE, 2400),  # not the amount now proposed
    ("CS-2026-00438", 2314),  # a repair, which never goes in a batch
])
def test_a_batch_approves_nothing_if_any_of_it_changed(demo, stale):
    client = demo[0]
    for case_id in (MARISOL, OWEN, TWO_PEOPLE):
        ready(demo, case_id)
    ready(demo, "CS-2026-00438", findings("minor", parts={"roof": True, "gutters": True}))
    assert decide(client, OWEN, "advance", "approve", 2400).status_code == 204

    reply = approve_batch(client, (MARISOL, 2400), stale)

    assert reply.status_code == 409 and stale[0] in reply.json()["detail"]
    assert written(client, MARISOL) == ([], [])


@pytest.mark.parametrize("headers, params", [
    ({}, {"as": "adjuster"}),
    ({}, None),
    *((acting_as(role["id"]), None) for role in access.ROLES if role["id"] != "adjuster"),
])
def test_only_the_assigned_adjuster_named_in_the_header_can_approve_a_batch(demo, headers, params):
    client, _, store, _ = demo
    ready(demo, MARISOL)

    reply = approve_batch(client, (MARISOL, 2400), headers=headers, params=params)

    assert reply.status_code == 403
    assert written(client, MARISOL) == ([], [])
    if headers:  # with no header at all, the app refuses any change before it looks at the claim
        assert store.access_log()[-1]["outcome"] == "refused"


def test_an_advance_that_fails_a_check_stays_out_of_the_batch_and_says_why(demo):
    client, _, store, _ = demo
    ready(demo, MARISOL)
    case = store.case(MARISOL)
    case["policy"]["coverage_d_living_expense"] = 2000  # below the advance
    store.save_case(case)

    assert [(c["title"], c["passed"]) for c in offered(client, MARISOL)["checks"] if not c["passed"]] == [
        ("The coverage applies", False)]
    assert approve_batch(client, (MARISOL, 2400)).status_code == 409
    assert written(client, MARISOL) == ([], [])


def test_a_batch_names_each_claim_once(demo):
    client = demo[0]
    ready(demo, MARISOL)

    assert approve_batch(client, (MARISOL, 2400), (MARISOL, 2400)).status_code == 422
    assert written(client, MARISOL) == ([], [])

