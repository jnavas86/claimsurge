"""Capability 10, the results view's numbers: the new path's minutes come from the decision view and count once a
claim has nothing left to decide, model cost comes from the agents' log, corrections are kept as test cases, and the
image test matches its scoring runs. Made-up agent answers, in-memory stores. No model, no Azure, no cost.
"""

import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest

from tests.fast.test_access import DANA, acting_as
from tests.fast.test_decisions import MARISOL, OWEN, demo, ready  # noqa: F401 (the fixture)

ROOT = Path(__file__).parents[2]


def decide(client, case_id, kind, action, amount=None, reason="", seconds=None, headers=DANA):
    body = {"kind": kind, "action": action, "amount": amount, "reason": reason}
    sent = {} if seconds is None else {"x-claimsurge-seconds": str(seconds)}
    return client.post(f"/api/cases/{case_id}/decisions", json=body, headers={**headers, **sent})


def results(client):
    reply = client.get("/api/results", headers=DANA)
    assert reply.status_code == 200, reply.text
    return reply.json()


def timed(client):
    return {row["case_id"]: row for row in results(client)["timed"]}


def test_before_any_decision_nothing_is_timed(demo):
    client = demo[0]
    shown = results(client)
    assert shown["timed"] == [] and shown["timed_minutes"] is None and shown["corrections"] == []
    assert shown["cost"] == {"claims": 0, "total_usd": 0, "per_claim_usd": None}


def test_a_claim_counts_from_its_first_open_to_its_last_decision(demo):
    client, _, _, clock = demo
    ready(demo, OWEN)  # an advance and a repair to decide
    client.get(f"/api/cases/{OWEN}", headers=DANA)
    clock.now += timedelta(minutes=20)

    assert decide(client, OWEN, "advance", "approve", 2400, seconds=75).status_code == 204
    row = timed(client)[OWEN]
    assert row["still_waiting"] and results(client)["timed_minutes"] is None  # the repair is still to decide
    assert decide(client, OWEN, "repair", "approve", 8147, seconds=150).status_code == 204

    shown = results(client)
    [row] = shown["timed"]
    assert row["seconds"] == 150 and not row["still_waiting"]
    assert shown["timed_minutes"] == 2.5
    assert 1200 <= row["open_seconds"] < 1260  # open 20 minutes, but only 150 seconds counted


def test_the_average_leaves_out_claims_that_still_wait(demo):
    client = demo[0]
    ready(demo, MARISOL)  # only the advance is ready
    ready(demo, OWEN)
    decide(client, MARISOL, "advance", "approve", 2400, seconds=60)
    decide(client, OWEN, "advance", "approve", 2400, seconds=600)

    assert timed(client)[OWEN]["still_waiting"]
    assert results(client)["timed_minutes"] == 1


def test_no_time_or_an_impossible_one_is_not_counted(demo):
    client = demo[0]
    ready(demo, MARISOL)
    for sent in (None, "soon", "nan", "inf", "-5", "0", "90000"):
        assert decide(client, MARISOL, "advance", "send_back", reason="Again.", seconds=sent).status_code == 204
        assert results(client)["timed"] == [], sent


def test_a_refused_decision_leaves_no_time_and_no_test_case(demo):
    client = demo[0]
    ready(demo, MARISOL)
    assert decide(client, MARISOL, "advance", "approve", 1, seconds=60).status_code == 409
    assert decide(client, MARISOL, "advance", "send_back", seconds=60).status_code == 422
    assert results(client)["timed"] == [] and results(client)["corrections"] == []


def test_a_change_and_a_send_back_are_kept_as_test_cases_and_an_approval_is_not(demo):
    client, _, store, _ = demo
    ready(demo, MARISOL)
    ready(demo, OWEN)
    decide(client, MARISOL, "advance", "change", 1800, "  Ten days, not fourteen.  ")
    decide(client, OWEN, "advance", "send_back", reason="Ask about the hotel.")
    decide(client, OWEN, "repair", "approve", 8147)

    changed, sent_back = results(client)["corrections"]
    assert (changed["case_id"], changed["action"], changed["recommended_amount"], changed["amount"],
            changed["reason"], changed["adjuster"]) == (MARISOL, "changed the amount", 2400, 1800,
                                                        "Ten days, not fourteen.", "Dana Whitfield")
    assert (sent_back["case_id"], sent_back["action"], sent_back["amount"]) == (OWEN, "sent back", None)
    # What the agents read and concluded is kept with it, so the agents can be tested on it.
    [case] = [item for item in store.results() if item["case_id"] == MARISOL]
    assert case["agents"]["reading"]["findings"]["dwelling"]["damage"]
    assert case["agents"]["checklist"]["payments"]


def test_reset_clears_the_times_and_the_test_cases(demo):
    client = demo[0]
    ready(demo, MARISOL)
    decide(client, MARISOL, "advance", "change", 1800, "Ten days.", seconds=60)
    assert results(client)["timed"] and results(client)["corrections"]

    client.post("/api/reset", headers=DANA)

    shown = results(client)
    assert shown["timed"] == [] and shown["corrections"] == [] and shown["timed_minutes"] is None


def test_model_cost_per_claim_is_the_log_total_over_claims_that_cost_something(demo):
    client, _, store, _ = demo
    for case_id, costs in [(MARISOL, [0, 0.0004, 0.0012]), (OWEN, [0.0006]), ("CS-2026-00445", [0])]:
        case = store.case(case_id)
        case["agent_log"] = [{"agent": "evidence", "cost_usd": cost} for cost in costs]
        store.save_case(case)

    cost = results(client)["cost"]
    assert (cost["claims"], cost["total_usd"]) == (2, 0.0022)
    assert cost["per_claim_usd"] == pytest.approx(0.0011)


def test_only_the_desk_adjuster_and_the_supervisor_see_the_results(demo):
    client = demo[0]
    for headers in ({}, acting_as("policyholder"), acting_as("policyholder-lucia"), acting_as("siu"),
                    acting_as("nobody")):
        assert client.get("/api/results", headers=headers).status_code == 403
    assert client.get("/api/results", headers=acting_as("supervisor")).status_code == 200


def test_the_image_test_and_the_assumptions_reach_the_screen(demo):
    shown = results(demo[0])
    image = shown["image_test"]
    assert image["matched"] + image["unsure"] + len(image["misses"]) == image["readings"] > 0
    inputs = shown["assumptions"]["inputs"]
    assert set(inputs["basis"]) == {key for key in inputs if key not in ("basis", "note")}
    assert all(step["basis"] for step in shown["assumptions"]["steps"] + shown["assumptions"]["claimsurge_steps"])


def test_the_image_test_summary_matches_the_scoring_runs():
    checked = subprocess.run([sys.executable, ROOT / "scripts" / "summarize_image_test.py", "--check"],
                             cwd=ROOT, capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
