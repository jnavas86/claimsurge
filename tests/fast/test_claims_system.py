"""The stand-in claims system and its connector, against an in-memory Cosmos DB. No model, no Azure, no cost."""

import pytest
from fastapi.testclient import TestClient

from app import sample_data
from app.connector import APPROVED, ClaimsSystem, ClaimsSystemError, connect
from app.main import create_app
from tests.fake_cosmos import fake_claims_system

MARISOL = "HO-3 884120"  # made up, as in the approved design
RENEE = {"x-claimsurge-person": "supervisor"}  # a change needs to say who is acting


@pytest.fixture
def claims():
    system, _ = fake_claims_system()
    sample_data.load(system)
    return system


def file_claim(claims, claim_id="CS-2026-00417"):
    return claims.file_claim(claim_id, policy_id=MARISOL, loss_date="2026-10-08", description="Roof gone")


def test_the_sample_policies_load_once_and_can_be_read():
    claims, database = fake_claims_system()
    sample_data.load(claims)
    sample_data.load(claims)
    assert len(claims.policies()) == 200
    assert claims.policy(MARISOL)["holder"] == "Marisol Vega"
    assert database.containers["policies"].writes == 200, "a second load must not write unchanged policies"
    assert "_etag" not in claims.policy(MARISOL)


def test_a_claim_a_decision_and_a_payment_request_are_written(claims):
    file_claim(claims)
    decision = claims.record_decision("CS-2026-00417", outcome=APPROVED, amount=2400, adjuster="Dana Whitfield")
    claims.request_payment("CS-2026-00417", decision["id"])

    [claim] = claims.claims()
    assert (claim["policy_id"], claim["decisions"][0]["decided_by"]) == (MARISOL, "Dana Whitfield")
    [payment] = claim["payment_requests"]
    assert (payment["amount"], payment["requested_by"]) == (2400, "Dana Whitfield")


def test_the_claims_system_refuses_what_it_should(claims):
    with pytest.raises(ClaimsSystemError, match="no policy"):
        claims.file_claim("CS-1", policy_id="HO-3 000000", loss_date="2026-10-08", description="")
    file_claim(claims)
    with pytest.raises(ClaimsSystemError, match="already on file"):
        file_claim(claims)
    with pytest.raises(ClaimsSystemError, match="name of the adjuster"):
        claims.record_decision("CS-2026-00417", outcome=APPROVED, amount=2400, adjuster="  ")
    with pytest.raises(ClaimsSystemError, match="no claim"):
        claims.record_decision("CS-404", outcome=APPROVED, amount=1, adjuster="Dana Whitfield")

    sent_back = claims.record_decision("CS-2026-00417", outcome="sent back", amount=0, adjuster="Dana Whitfield")
    for decision_id in (sent_back["id"], "DEC-none"):
        with pytest.raises(ClaimsSystemError, match="approved"):
            claims.request_payment("CS-2026-00417", decision_id)

    approval = claims.record_decision("CS-2026-00417", outcome=APPROVED, amount=2400, adjuster="Dana Whitfield")
    claims.request_payment("CS-2026-00417", approval["id"])
    with pytest.raises(ClaimsSystemError, match="already has a payment"):
        claims.request_payment("CS-2026-00417", approval["id"])


def test_removing_one_claim_leaves_the_others(claims):
    file_claim(claims)
    file_claim(claims, "CS-2")
    decision = claims.record_decision("CS-2", outcome=APPROVED, amount=1, adjuster="Setup check")
    claims.request_payment("CS-2", decision["id"])
    claims.remove_claim("CS-2")
    assert [claim["claim_id"] for claim in claims.claims()] == ["CS-2026-00417"]
    assert len(claims.policies()) == 200


def test_reset_brings_back_the_starting_state(claims, tmp_path):
    file_claim(claims)
    decision = claims.record_decision("CS-2026-00417", outcome=APPROVED, amount=2400, adjuster="Dana Whitfield")
    claims.request_payment("CS-2026-00417", decision["id"])
    client = TestClient(create_app(True, tmp_path, claims))
    assert len(client.get("/api/claims-system/claims").json()) == 1

    assert client.post("/api/reset", headers=RENEE).status_code == 204
    assert client.get("/api/claims-system/claims").json() == []
    assert len(client.get("/api/claims-system/policies").json()) == 200


def test_starting_the_app_loads_the_policies(tmp_path):
    claims, _ = fake_claims_system()
    with TestClient(create_app(True, tmp_path, claims)) as client:
        assert len(client.get("/api/claims-system/policies").json()) == 200


def test_the_app_still_starts_when_the_claims_system_cannot_be_reached(tmp_path):
    def no_access():
        raise RuntimeError("Forbidden")

    with TestClient(create_app(True, tmp_path, ClaimsSystem(no_access))) as client:
        assert client.get("/api/roles").status_code == 200


def test_without_a_claims_system_the_list_says_so_and_reset_still_works(tmp_path):
    client = TestClient(create_app(True, tmp_path, connect({})))
    assert client.get("/api/claims-system/policies").status_code == 503
    assert client.post("/api/reset", headers=RENEE).status_code == 204


def test_the_claims_screen_needs_sign_in_and_is_served(tmp_path):
    (tmp_path / "index.html").write_text("<title>ClaimSurge</title>", encoding="utf-8")
    hosted = TestClient(create_app(False, tmp_path))
    assert hosted.get("/claims-system").status_code == 401
    assert hosted.get("/api/claims-system/claims").status_code == 401
    local = TestClient(create_app(True, tmp_path))
    assert "ClaimSurge" in local.get("/claims-system").text
