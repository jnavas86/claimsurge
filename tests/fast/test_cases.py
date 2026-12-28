"""Capability 1: loading the storm opens cases, with in-memory stores. No model, no Azure, no cost."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main, sample_data
from app.connector import ClaimsSystem, in_memory
from app.main import create_app
from app.store import checks, working_store
from tests.fake_cosmos import fake_claims_system

MARISOL = "HO-3 884120"  # made up, as in the approved design
DANA = {"x-claimsurge-person": "adjuster"}  # the desk adjuster, who is assigned the sample claims


@pytest.fixture
def demo(tmp_path):
    claims, database = fake_claims_system()
    store = working_store.in_memory()
    with TestClient(create_app(True, tmp_path, claims, store), headers=DANA) as client:
        yield client, database, store


def writes(database):
    return sum(container.writes for container in database.containers.values())


def test_loading_the_storm_opens_a_case_for_every_home_in_the_path_and_no_other(demo):
    client, database, store = demo
    assert client.get("/api/storm").json()["cases"] == 0
    written = writes(database)

    status = client.post("/api/storm").json()

    assert (status["homes_in_path"], status["cases"]) == (129, 129)
    assert writes(database) == written, "loading the storm wrote to the claims system"
    cases = {case["policy_id"]: case for case in store.cases()}
    outside = [p["policy_id"] for p in sample_data.policies() if p["km_from_storm_center"] > 9]
    assert len(outside) == 71 and not set(outside) & set(cases)
    marisol = cases[MARISOL]
    assert (marisol["case_id"], marisol["policy"]["holder"]) == ("CS-2026-00417", "Marisol Vega")
    assert marisol["policy"]["coverage_a_dwelling"] == 320000
    assert [picture["name"] for picture in marisol["pictures"]] == ["aerial_before", "aerial_after"]
    assert sum(bool(case["pictures"]) for case in cases.values()) == 20


def test_loading_twice_opens_nothing_new_and_reset_removes_the_cases(demo):
    client, _, store = demo
    client.post("/api/storm")
    opened = store.cases()
    client.post("/api/storm")
    assert store.cases() == opened
    assert client.post("/api/reset").status_code == 204
    assert client.get("/api/cases").json() == []


def test_pictures_are_sent_at_the_screen_size_and_kept_by_the_browser(demo):
    client, *_ = demo
    client.post("/api/storm")
    url = client.get("/api/cases/CS-2026-00417").json()["pictures"][1]["url"]
    for width in (344, 688):
        reply = client.get(f"{url}&width={width}")
        assert reply.headers["cache-control"] == "private, max-age=31536000, immutable"
        picture = Image.open(io.BytesIO(reply.content))
        assert picture.size == (width, width)
        assert b"AI-generated" in picture.info["comment"]
    assert client.get(f"{url}&width=1024").status_code == 404


def test_a_home_without_imagery_has_no_pictures(demo):
    client, _, store = demo
    client.post("/api/storm")
    assert {line["storm"] for line in client.get("/api/cases").json()} == {"Hurricane Calista"}
    assert sum(not case["pictures"] for case in store.cases()) == 109
    # None of Dana's claims lacks imagery, so take Marisol's away.
    case = store.case("CS-2026-00417")
    store.save_case({**case, "pictures": []})
    assert client.get("/api/cases/CS-2026-00417").json()["pictures"] == []
    assert client.get("/api/cases/CS-2026-00417/pictures/aerial_before?width=344").status_code == 404
    assert client.get("/api/cases/CS-2026-99999").status_code == 404


def test_the_in_memory_stores_pass_the_store_checks():
    claims, store = in_memory(), working_store.in_memory()
    checks.check_claims_system(claims)
    checks.check_working_store(store, claims)
    checks.check_access_log(store)
    checks.check_results(store)
    checks.check_model_use(store)
    assert store.cases() == [] and claims.claims() == [], "the checks left records behind"
    assert store.access_log() == [] and store.results() == [], "the checks left records behind"


def test_the_store_check_leaves_cases_that_were_there_before(demo):
    client, database, store = demo
    client.post("/api/storm")
    opened = store.cases()
    checks.check_working_store(store, ClaimsSystem(lambda: database))
    assert store.cases() == opened


def test_a_local_run_keeps_its_data_in_memory(monkeypatch):
    monkeypatch.setenv("CLAIMSURGE_LOCAL_MODE", "1")
    monkeypatch.delenv("WEBSITE_SITE_NAME", raising=False)
    monkeypatch.setenv("COSMOS_ENDPOINT", "https://not-used.invalid")  # a local run never reads Azure
    with TestClient(main.build_app()) as client:
        assert client.post("/api/storm", headers=DANA).json()["cases"] == 129
