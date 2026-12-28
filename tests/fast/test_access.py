"""Capability 7: an adjuster opens only her claims, until the assignment ends, and every open and refusal is logged.
In-memory stores, and a clock the check moves by hand, so nothing waits. No model, no Azure, no cost."""

import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import access, sample_data
from app.agents import team
from app.api.cases import agent_team
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_claim_run import Assistant, Coordinator, Reader

MARISOL = "CS-2026-00417"  # assigned to Dana, as all the sample claims are
NOT_HERS = "CS-2026-01001"  # a home in the storm's path that isn't Dana's


def acting_as(role: str) -> dict:
    return {"x-claimsurge-person": role}


DANA = acting_as("adjuster")
RENEE = acting_as("supervisor")


class Clock:
    """The app's clock in this check."""

    def __init__(self):
        self.now = datetime.now(timezone.utc)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def demo(tmp_path):
    claims, _ = fake_claims_system()
    store, clock = working_store.in_memory(), Clock()
    with TestClient(create_app(True, tmp_path, claims, store, now=clock)) as client:
        client.post("/api/storm", headers=RENEE)
        yield client, store, clock


def logged(store) -> list[tuple]:
    return [(entry["who"], entry["outcome"], entry["case_id"]) for entry in store.access_log()]


def test_the_adjuster_opens_her_claim_and_the_log_says_who_and_when(demo):
    client, store, clock = demo

    assert client.get(f"/api/cases/{MARISOL}", headers=DANA).status_code == 200

    [entry] = store.access_log()
    assert (entry["who"], entry["role"], entry["outcome"]) == ("Dana Whitfield", "desk adjuster", "opened")
    assert (entry["case_id"], entry["at"]) == (MARISOL, clock.now.isoformat(timespec="seconds"))


def test_a_claim_that_isnt_hers_is_refused_logged_and_not_listed(demo):
    client, store, _ = demo

    reply = client.get(f"/api/cases/{NOT_HERS}", headers=DANA)

    assert reply.status_code == 403
    assert reply.json()["detail"] == f"{NOT_HERS} isn’t assigned to Dana Whitfield, so it can’t be opened."
    assert logged(store) == [("Dana Whitfield", "refused", NOT_HERS)]
    listed = {line["case_id"] for line in client.get("/api/cases", headers=DANA).json()}
    assert listed == set(sample_data.claim_numbers().values()), "the list shows claims that aren't hers"


def test_access_ends_at_the_assignments_end_time(demo):
    client, store, clock = demo
    ends = datetime.fromisoformat(store.case(MARISOL)["opened_at"]) + access.ASSIGNED_FOR

    clock.now = ends - timedelta(seconds=1)
    assert client.get(f"/api/cases/{MARISOL}", headers=DANA).status_code == 200

    clock.now = ends
    reply = client.get(f"/api/cases/{MARISOL}", headers=DANA)

    assert reply.status_code == 403 and f"access to {MARISOL} ended on" in reply.json()["detail"]
    assert client.get(f"/api/cases/{MARISOL}/pictures/aerial_after?width=344&as=adjuster").status_code == 403
    assert client.get("/api/cases", headers=DANA).status_code == 403
    assert [entry["outcome"] for entry in store.access_log()] == ["opened", "refused", "refused"]


@pytest.mark.parametrize(
    "role, name",
    [("supervisor", "Renee Okafor"), ("siu", "Victor Lam"), ("policyholder", "Marisol Vega"), (None, None)],
)
def test_no_one_but_the_assigned_adjuster_opens_a_claim(demo, role, name):
    client, store, _ = demo

    reply = client.get(f"/api/cases/{MARISOL}", headers=acting_as(role) if role else {})

    assert reply.status_code == 403
    assert logged(store) == [(name, "refused", MARISOL)]


def test_every_address_with_a_case_number_checks_who_is_asking(demo):
    """Later tasks add addresses under a case. Each one must refuse a claim that isn't the person's."""
    client, *_ = demo
    paths = {path: ways for path, ways in client.app.openapi()["paths"].items() if "{case_id}" in path}
    assert paths
    for path, ways in paths.items():
        address = re.sub(r"\{\w+\}", "aerial_after", path.replace("{case_id}", NOT_HERS))
        for method in ways:
            reply = client.request(method, f"{address}?width=344", headers=DANA)
            assert reply.status_code == 403, f"{method} {path} let Dana into a claim that isn't hers"


def test_every_address_the_case_view_gives_out_works_as_an_img_asks_for_it(demo):
    """An <img> can't send who is asking, so each picture's or photo's address has to say it."""
    client, *_ = demo
    found = client.get(f"/api/cases/{MARISOL}", headers=DANA).json()
    addresses = [text for text in strings(found) if text.startswith("/api/")]
    assert addresses
    for address in addresses:
        assert client.get(f"{address}{'&' if '?' in address else '?'}width=344").status_code == 200, address


def strings(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for each in value:
            yield from strings(each)
    elif isinstance(value, str):
        yield value


def test_the_phone_view_is_the_policyholders_own_and_each_open_is_logged(demo):
    client, store, _ = demo

    mine = client.get("/api/policyholder", headers=acting_as("policyholder")).json()["case"]
    for shown in mine["pictures"] + mine["sample_photos"]:
        assert client.get(f"{shown['url']}&width=344").status_code == 200
    assert client.get("/api/policyholder", headers=DANA).status_code == 403

    assert logged(store) == [("Marisol Vega", "opened", MARISOL), ("Dana Whitfield", "refused", MARISOL)]


def test_reset_starts_the_log_over(demo):
    client, store, _ = demo
    client.get(f"/api/cases/{MARISOL}", headers=DANA)

    assert client.post("/api/reset", headers=DANA).status_code == 204

    assert store.access_log() == []


# Another website can make a signed-in browser send a request, but not one with the header (see
# test_another_website_cant_make_up_a_decision in test_decisions.py), so no button works without it.


@pytest.mark.parametrize("path, sent, pressed_by", [
    ("/api/reset", None, "supervisor"),
    ("/api/storm", None, "supervisor"),
    ("/api/demo/sample-answers", None, "supervisor"),
    ("/api/policyholder/answer", {"damaged": True, "livable": True}, "policyholder"),
], ids=["reset demo", "load storm", "demo control", "policyholder's answer"])
def test_a_button_pressed_without_the_header_is_refused_and_changes_nothing(demo, path, sent, pressed_by):
    client, store, _ = demo
    # Agents that would run if the demo control were let in, so only the header stands in the way.
    client.app.dependency_overrides[agent_team] = lambda: team.Team(Coordinator(), Reader(*[None] * 99), Assistant())
    claims = client.app.state.claims
    before = store.cases(), claims.claims()

    for headers in ({}, {"x-claimsurge-person": "made-up-person"}):
        reply = client.post(path, json=sent, headers=headers)
        assert (reply.status_code, reply.json()["detail"]) == (
            403, "Nothing was changed: the request didn’t say who is acting.")

    assert (store.cases(), claims.claims()) == before
    assert client.post(path, json=sent, headers=acting_as(pressed_by)).is_success
