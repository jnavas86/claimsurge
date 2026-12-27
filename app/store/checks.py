"""Checks the stores must pass, written once. tests\\fast runs them on the in-memory stores, and
scripts\\check_stores.py runs them on the real databases, from inside the web app for check-azure.ps1.

They use the public methods only, and remove only what they add.
"""

import uuid

from app import cases, sample_data, storm
from app.connector import APPROVED, ClaimsSystem, imagery
from app.store.working_store import WorkingStore


def expect(true: bool, problem: str) -> None:
    if not true:
        raise AssertionError(problem)


def check_claims_system(claims: ClaimsSystem) -> str:
    """The sample policies can be read, and a claim, a decision and a payment request written."""
    sample_data.load(claims)
    policies = claims.policies()
    expected = len(sample_data.policies())
    expect(len(policies) == expected, f"{len(policies)} policies, expected {expected}")

    claim_id = f"SETUP-CHECK-{uuid.uuid4().hex[:8]}"
    try:
        claims.file_claim(claim_id, policy_id=policies[0]["policy_id"], loss_date="2026-10-08", description="Setup check")
        decision = claims.record_decision(claim_id, outcome=APPROVED, amount=1, adjuster="Setup check")
        claims.request_payment(claim_id, decision["id"])
        [mine] = [claim for claim in claims.claims() if claim["claim_id"] == claim_id]
        expect(
            len(mine["decisions"]) == len(mine["payment_requests"]) == 1,
            "the decision or the payment request didn't come back",
        )
    finally:
        claims.remove_claim(claim_id)
    return f"read {len(policies)} policies; wrote, read back and removed a claim, a decision and a payment request"


def check_working_store(store: WorkingStore, claims: ClaimsSystem) -> str:
    """Capability 1: loading the storm opens a case for every home in its path and no other, with the policy's
    details and the pictures there are of it. Nothing is written to the claims system. Cases that were there
    before the check stay."""
    path = storm.load()
    records = claims.policies(), claims.claims()
    policies = {policy["policy_id"]: policy for policy in records[0]}
    # The made-up data gives each home's distance from the storm, worked out apart from the app's rule.
    in_path = {key for key, policy in policies.items() if policy["km_from_storm_center"] <= path["damage_half_width_km"]}
    sampled = set(sample_data.claim_numbers())
    before = {case["case_id"] for case in store.cases()}
    try:
        cases.open_cases(claims, store)
        opened = store.cases()
        by_policy = {case["policy_id"]: case for case in opened}
        expect(len(opened) == len(by_policy), "a home has two cases")
        expect(set(by_policy) == in_path, f"{len(by_policy)} cases for {len(in_path)} homes in the path")
        for policy_id, case in by_policy.items():
            details = {key: value for key, value in policies[policy_id].items() if key not in cases.NOT_COPIED}
            expect(case["policy"] == details, f"{case['case_id']} doesn't carry its policy's details")
            names = {picture["name"] for picture in case["pictures"]}
            wanted = set(imagery.AERIALS) if policy_id in sampled else set()
            expect(names == wanted, f"{case['case_id']} has pictures {sorted(names)}")
        first = next(case for case in opened if case["pictures"])
        expect(store.case(first["case_id"]) == first, "a case didn't read back as it was stored")
        # A case is saved again with its checklist and log, then put back as it was.
        changed = {**first, "agent_log": ["setup check"]}
        store.update_case(changed)
        try:
            expect(store.case(first["case_id"]) == changed, "a change to a case didn't save")
        finally:
            store.update_case(first)
        expect(
            all(imagery.picture(first["policy_id"], name, imagery.WIDTHS[0]) for name in imagery.AERIALS),
            f"the pictures of {first['case_id']} can't be made",
        )
        expect(cases.open_cases(claims, store) == 0, "loading the storm twice opened cases again")
        expect((claims.policies(), claims.claims()) == records, "the claims system changed")
        pictured = sum(1 for case in opened if case["pictures"])
    finally:
        for case in store.cases():
            if case["case_id"] not in before:
                store.remove_case(case["case_id"])
    return f"{len(opened)} cases for {path['name']}, {pictured} with pictures; the claims system was not written to"
