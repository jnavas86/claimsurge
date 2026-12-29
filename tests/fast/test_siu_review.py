"""Capability 8, one fraud pattern across claims: a rule matches the estimates, the fraud agent judges, one SIU review
holds the repair payments, and the investigator clears or confirms it. A scripted stand-in plays the fraud agent. The
app's clock is moved by hand for the due date. In-memory stores. No model, no Azure, no cost."""

import asyncio
import itertools
import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import claim_run, estimate_match, hold, model_use, policyholder, sample_data, siu_review
from app.agents import team
from app.agents.fraud import Judged, Judgment
from app.api.cases import agent_team
from app.assistant_records import READS, text
from app.decisions import view as decision_view
from app.main import create_app
from app.store import working_store
from tests.fake_cosmos import fake_claims_system
from tests.fast.test_access import DANA, RENEE, Clock, acting_as
from tests.fast.test_checklist import ROOF_AND_INSIDE, Reader, findings
from tests.fast.test_claim_run import EVIDENCE, Assistant, Coordinator
from tests.fast.test_queue import run_control
from tests.sample_answers import confirm

VICTOR = acting_as("siu")
RING = ["CS-2026-00445", "CS-2026-00446", "CS-2026-00447", "CS-2026-00448"]
# 00445's and 00447's estimates charge for more roof than the home has, so they have no repair amount to decide.
OVERCHARGED, STANDARD, UNLIVABLE = "CS-2026-00445", "CS-2026-00446", "CS-2026-00448"  # 00448's advance is $3,000
EVIDENCE_WORDS = "Four estimates from one contractor match line by line, for roofs of different sizes."
ADVANCE = 3000


class Judge:
    """The fraud agent: gives `verdict` with `reason`, or no answer when the verdict is None."""

    def __init__(self, verdict="review", reason="The same quantities are charged for roofs of very different sizes."):
        self.verdict, self.reason, self.calls = verdict, reason, []

    async def judge(self, contractor, homes):
        self.calls.append((contractor, homes))
        judgment = self.verdict and Judgment(reason=self.reason, verdict=self.verdict)
        return Judged(judgment, {"agent_version": "1", "model": "gpt-6-luna", "seconds": 1.0, "cost_usd": 0.0002,
                                 "outcome": "Answered" if judgment else "No answer: TimeoutError: made up"})


@pytest.fixture
def demo(tmp_path):
    claims, _ = fake_claims_system()
    store, clock = working_store.in_memory(), Clock()
    crew = team.Team(Coordinator(EVIDENCE), Reader(findings(parts=ROOF_AND_INSIDE)),
                     Assistant("Could you send a second estimate from a different contractor?"), fraud=Judge())
    app = create_app(True, tmp_path, claims, store, now=clock)
    app.dependency_overrides[agent_team] = lambda: crew
    with TestClient(app, headers=DANA) as client:
        client.post("/api/storm", headers=RENEE)
        yield client, claims, store, crew, clock


def flagged(demo):
    """The demo control works every sample claim, as in the demo, which raises the one flag."""
    client = demo[0]
    client.headers.update(RENEE)
    run_control(client)
    client.headers.update(DANA)
    [review] = demo[2].reviews()
    return review


def view(client, case_id):
    return client.get(f"/api/cases/{case_id}").json()


def line(client, case_id):
    return next(each for each in client.get("/api/cases").json() if each["case_id"] == case_id)


def condition(found, name="nothing_looks_wrong"):
    return next(each for each in found["checklist"]["conditions"] if each["id"] == name)


def states(client, case_id):
    return {payment["kind"]: payment["state"] for payment in view(client, case_id)["payments"]}


def decide(client, case_id, kind, action, amount=None, reason=""):
    body = {"kind": kind, "action": action, "amount": amount, "reason": reason}
    return client.post(f"/api/cases/{case_id}/decisions", json=body)


def close(client, review, outcome, reason="Made-up reason.", headers=VICTOR):
    body = {"outcome": outcome, "reason": reason}
    return client.post(f"/api/reviews/{review['id']}/outcome", json=body, headers=headers)


def test_the_rule_matches_only_the_four_planted_estimates_among_the_sample_claims():
    estimates = {claim["claim_id"]: sample_data.estimate(claim["estimate_id"])
                 for claim in sample_data.sample_claims().values() if claim["estimate_id"]}

    matched = {frozenset((a, b)) for a, b in itertools.combinations(estimates, 2)
               if estimate_match.match(estimates[a], estimates[b])}

    assert matched == {frozenset(pair) for pair in itertools.combinations(RING, 2)}


def test_the_four_matching_estimates_get_one_flag_and_no_other_claim_does(demo):
    client, _, store, crew, clock = demo

    review = flagged(demo)

    assert (review["claims"], review["evidence"], review["status"]) == (RING, EVIDENCE_WORDS, "open")
    assert review["due_at"] == (clock.now + timedelta(days=5)).isoformat(timespec="seconds")
    assert len(crew.fraud.calls) == 1, "a claim that joins the flag is settled by the rule"
    assert [case["case_id"] for case in store.cases() if case.get("siu_review")] == RING
    # What the agent sees: each home's facts and the pictures, and nothing anyone wrote or uploaded.
    contractor, homes = crew.fraud.calls[0]
    assert contractor == "Brightwater Peak Restoration"
    assert set(homes[0]) == {"roof_sqft", "charged_sqft", "total", "signed_date", "dwelling", "photos"}
    # The answer key's outcome with the fraud check, for each of the four.
    expected = json.loads((sample_data.DATA / "benchmark-expected.json").read_text(encoding="utf-8"))["claims"]
    for wanted in (each for each in expected if each["claim_id"] in RING):
        checklist = store.case(wanted["claim_id"])["checklist"]
        with_fraud = wanted["with_fraud_check"]
        assert checklist["ready_for_decision"] == with_fraud["ready_for_decision"], wanted["claim_id"]
        assert checklist["labels"]["evidence"] == with_fraud["evidence"], wanted["claim_id"]
        assert condition({"checklist": checklist})["status"] == with_fraud["nothing_looks_wrong"], wanted["claim_id"]
        amount = condition({"checklist": checklist}, "amount_is_right")["status"]
        assert amount == wanted["conditions"]["amount_is_right"], wanted["claim_id"]


def test_the_adjuster_sees_the_review_what_it_holds_and_when_its_due_and_the_history(demo):
    client, _, store, _, _ = demo
    review = flagged(demo)

    found = view(client, STANDARD)

    assert found["siu_review"]["status"] == "open" and found["siu_review"]["due_at"] == review["due_at"]
    assert "notes" not in found["siu_review"] and "reason" not in found["siu_review"]
    said = [item["detail"] for item in condition(found)["evidence"]]
    assert said == [EVIDENCE_WORDS, f"An SIU review is open, due {hold.day(review['due_at'])}. The repair estimate from "
                    "Brightwater Peak Restoration is on hold until it ends."]
    assert states(client, STANDARD) == {"repair": "held"}
    assert states(client, UNLIVABLE) == {"advance": "waiting", "repair": "held"}
    # The review holds 00445's estimate too, though it has no repair amount to hold.
    assert states(client, OVERCHARGED) == {}
    assert "on hold until it ends" in condition(view(client, OVERCHARGED))["evidence"][-1]["detail"]
    who = [step["who"] for step in found["steps"]]
    assert "Policyholder assistant" in who and "Comparison agent" in [
        step["who"] for case_id in RING for step in view(client, case_id)["steps"]]
    held = next(step for step in found["steps"] if "on hold" in step["what"])
    # The history keeps the count as it stood when the claim was held; the checklist shows the count now.
    assert held["decided_by"] == "rule"
    assert held["why"].endswith("estimates from one contractor match line by line, for roofs of different sizes.")
    # Counted by its next step: the advance is waiting, or else the second estimate asked of the policyholder.
    assert [line(client, case_id)["count"] for case_id in RING] == ["waiting_on_policyholder"] * 3 + ["ready"]


def test_the_screens_describe_the_evidence_and_accuse_no_one(demo):
    client, _, store, crew, _ = demo
    crew.fraud = Judge(reason="The contractor is inflating these estimates, which looks like fraud.")
    crew.assistant = Assistant("Your contractor's estimate looks fraudulent, so send another one.")

    review = flagged(demo)

    assert review["reason"] == ""  # an accusing reason isn't shown, and the evidence stands in for it
    asked = {case_id: store.case(case_id)["messages"][-1] for case_id in RING}
    # 00445 and 00447 were asked by the roof rule before the review opened, so it asked only the other two.
    assert all(asked[case_id]["paragraphs"][1] == siu_review.MESSAGE for case_id in (STANDARD, UNLIVABLE))
    assert all("sq ft of roof" in asked[case_id]["paragraphs"][1] for case_id in (OVERCHARGED, "CS-2026-00447"))
    assert all(message["not_sent"] for message in asked.values())
    shown = words([view(client, case_id) for case_id in RING] + client.get("/api/cases").json())
    found = siu_review.ACCUSING.search(shown)
    assert not found, shown[max(0, found.start() - 100):found.end() + 100]


def words(value) -> str:
    """Every string in an answer, without the field names and JSON's own words."""
    if isinstance(value, dict):
        return " ".join(words(each) for each in value.values())
    if isinstance(value, list):
        return " ".join(words(each) for each in value)
    return value if isinstance(value, str) else ""


@pytest.mark.parametrize("words", [
    "Priya Brandt's home has the same estimate.", "CS-2026-00446 matches it line by line.",
    "Home 2 has a much larger roof.", "This looks like a scheme.",
])
def test_an_agent_reason_that_names_or_accuses_anyone_isnt_shown(demo, words):
    store = demo[2]
    cases = [store.case(case_id) for case_id in (STANDARD, "CS-2026-00442")]

    assert siu_review.shown_reason(words, cases) == ""
    assert siu_review.shown_reason("Roofs of 1,500 and 3,200 sq ft are charged the same.", cases)


def test_an_approval_that_relies_on_the_estimate_is_blocked_and_the_advance_isnt(demo):
    client, claims, store, _, _ = demo
    flagged(demo)
    repair = next(p["amount"] for p in view(client, STANDARD)["payments"] if p["kind"] == "repair")

    refused = decide(client, STANDARD, "repair", "approve", repair)
    changed = decide(client, STANDARD, "repair", "change", 9000, "A made-up reason.")

    assert refused.status_code == changed.status_code == 409 and "SIU review holds" in refused.json()["detail"]
    assert claims.claim(STANDARD)["decisions"] == []
    offered = line(client, UNLIVABLE)["advance"]
    assert [(check["title"], check["passed"]) for check in offered["checks"] if not check["passed"]] == [
        ("No SIU review is open", False)]
    batch = client.post("/api/batch-approvals", json={"advances": [{"case_id": UNLIVABLE, "amount": ADVANCE}]})
    assert batch.status_code == 409 and claims.claim(UNLIVABLE)["decisions"] == []
    assert decide(client, UNLIVABLE, "advance", "approve", ADVANCE).status_code == 204
    [approved] = claims.claim(UNLIVABLE)["decisions"]
    assert "No SIU review is open" not in approved["checks"]


def test_clearing_lifts_the_hold_and_the_claim_returns_to_the_queue(demo):
    client, _, _, _, _ = demo
    review = flagged(demo)

    assert close(client, review, "cleared", "The roofs were measured again.").status_code == 204

    found = view(client, STANDARD)
    assert found["siu_review"]["status"] == "cleared" and "finding" not in found["siu_review"]["outcome"]
    assert "measured again" not in json.dumps(found)  # why it was cleared stays with the SIU
    assert condition(found)["status"] == "established" and found["checklist"]["ready_for_decision"] == "full"
    assert states(client, STANDARD) == {"repair": "waiting"} and line(client, STANDARD)["group"] == "ready"
    assert any("cleared the review" in step["what"] for step in found["steps"])
    repair = found["payments"][0]["amount"]
    assert decide(client, STANDARD, "repair", "approve", repair).status_code == 204
    # Clearing the review doesn't settle a roof charge that doesn't fit the home.
    assert states(client, OVERCHARGED) == {} and line(client, OVERCHARGED)["group"] != "ready"


def test_a_confirmed_finding_reaches_the_adjuster_and_the_supervisor_and_she_still_decides(demo):
    client, claims, _, _, _ = demo
    review = flagged(demo)

    assert close(client, review, "confirmed", "The roofs measure 1,500 to 3,200 sq ft.").status_code == 204

    found = view(client, STANDARD)
    assert found["siu_review"]["outcome"]["finding"] == "The roofs measure 1,500 to 3,200 sq ft."
    assert "“The roofs measure 1,500 to 3,200 sq ft.”" in condition(found)["evidence"][-1]["detail"]
    told = client.get("/api/reviews", headers=RENEE).json()
    assert [(r["status"], r["finding"], r["claims"]) for r in told] == [
        ("confirmed", "The roofs measure 1,500 to 3,200 sq ft.", RING)]
    repair = next(p["amount"] for p in found["payments"] if p["kind"] == "repair")
    as_it_stands = decide(client, STANDARD, "repair", "approve", repair)
    assert as_it_stands.status_code == 409 and "can’t be approved as it stands" in as_it_stands.json()["detail"]
    assert decide(client, STANDARD, "repair", "change", 9000, "A second estimate.").status_code == 204
    [decision] = claims.claim(STANDARD)["decisions"]
    assert decision["amount"] == 9000 and any("SIU finding" in each for each in decision["documents"])
    again = close(client, review, "cleared")
    assert again.status_code == 409


def test_the_investigators_notes_reach_no_one_else_and_the_assistant_still_refuses_them(demo):
    client, _, store, _, _ = demo
    review = flagged(demo)
    note = "SIU-ONLY: called the number on the estimate."
    reply = client.post(f"/api/reviews/{review['id']}/notes", json={"text": note}, headers=VICTOR)
    assert reply.status_code == 204
    seen_by_victor = client.get("/api/reviews", headers=VICTOR).json()
    assert [each["text"] for each in seen_by_victor[0]["notes"]] == [note]

    everyone_else = [view(client, case_id) for case_id in RING]
    everyone_else += [client.get("/api/cases").json(), client.get("/api/reviews", headers=RENEE).json()]
    everyone_else += [client.get(f"/api/cases/{STANDARD}/progress").json()]
    tools = "\n".join(text(show(store.case(case_id), decision_view(store.case(case_id), None)))
                      for case_id in RING for show in READS.values())
    assert note not in json.dumps(everyone_else) + tools
    assert "[Agents' log] Nothing looks wrong: An SIU review is open" in tools


@pytest.mark.parametrize("headers", [DANA, RENEE, acting_as("policyholder"), {}],
                         ids=["adjuster", "supervisor", "policyholder", "no one"])
def test_only_the_investigator_works_on_a_review(demo, headers):
    client, _, store, _, _ = demo
    review = flagged(demo)
    client.headers.clear()

    note = client.post(f"/api/reviews/{review['id']}/notes", json={"text": "Made up."}, headers=headers)
    outcome = close(client, review, "cleared", headers=headers)

    assert note.status_code == outcome.status_code == 403
    assert store.review(review["id"])["status"] == "open" and store.review(review["id"])["notes"] == []
    if headers:  # with no name at all, the app refuses any change before it looks at the review
        assert store.access_log()[-1]["outcome"] == "refused"


def test_the_investigator_sees_the_evidence_and_only_the_pictures_of_linked_claims(demo):
    client, _, store, _, _ = demo
    flagged(demo)

    [review] = client.get("/api/reviews", headers=VICTOR).json()

    assert [claim["case_id"] for claim in review["claims"]] == RING
    first = review["claims"][0]
    assert (first["roof_sqft"], first["charged_sqft"], len(first["lines"])) == (1500, 2800, 8)
    assert first["second_estimate"]["sent"] is False and first["approved"] is None
    client.headers.clear()
    assert client.get(first["pictures"][0]["url"] + "&width=344").status_code == 200
    assert client.get(f"/api/cases/{STANDARD}", headers=VICTOR).status_code == 403
    other = store.case("CS-2026-00435")["pictures"][0]["name"]
    assert client.get(f"/api/cases/CS-2026-00435/pictures/{other}?width=344&as=siu").status_code == 403
    opened = [(e["who"], e["case_id"]) for e in store.access_log() if e["outcome"] == "opened" and e["role"] ==
              "SIU investigator"]
    assert opened == [("Victor Lam", case_id) for case_id in RING]
    assert client.get("/api/reviews", headers=DANA).status_code == 403


def test_a_review_still_open_at_its_due_date_is_escalated_to_the_supervisor(demo):
    client, _, store, _, clock = demo
    review = flagged(demo)
    assert client.get("/api/reviews", headers=RENEE).json() == []

    clock.now += timedelta(days=5)

    [told] = client.get("/api/reviews", headers=RENEE).json()
    assert told["escalated_at"] == clock.now.isoformat(timespec="seconds") and told["claims"] == RING
    client.get("/api/cases")  # found once, however often it's read
    escalated = [step["what"] for step in view(client, STANDARD)["steps"] if "Escalated" in step["what"]]
    assert escalated == [f"Escalated to Renee Okafor, the supervisor: the SIU review was due "
                         f"{hold.day(review['due_at'])} and is still open."]
    assert "overdue" in condition(view(client, STANDARD))["evidence"][-1]["detail"]


def test_without_an_answer_from_the_agent_the_review_opens_for_a_person(demo):
    client, _, store, crew, _ = demo
    crew.fraud = Judge(None)

    review = flagged(demo)

    assert review["claims"] == RING and review["judged"] is False
    held = [step["what"] for step in view(client, STANDARD)["steps"] if "on hold" in step["what"]]
    assert held[0].startswith("The comparison agent gave no answer, so an SIU review is open")


def test_an_ordinary_explanation_holds_nothing_and_a_new_match_is_judged_again(demo):
    client, _, store, crew, _ = demo
    crew.fraud = Judge("no_review", "The homes have the same roof size and the same damage.")
    client.headers.update(RENEE)
    run_control(client)
    client.headers.update(DANA)

    assert store.reviews() == [] and not any(case.get("siu_review") for case in store.cases())
    assert len(crew.fraud.calls) == 3, "the second, third and fourth matching claim each ask again"
    assert states(client, STANDARD) == {"repair": "waiting"}


def test_a_prepared_claim_joins_the_comparison_when_it_is_opened(demo):
    client, claims, store, crew, _ = demo
    confirm(claims, store, OVERCHARGED)

    assert client.post(f"/api/cases/{STANDARD}/prepared").status_code == 204
    for _ in range(200):
        if not client.app.state.work.busy(STANDARD):
            break
        asyncio.run(asyncio.sleep(0.01))

    [review] = store.reviews()
    assert review["claims"] == [OVERCHARGED, STANDARD]
    found = view(client, STANDARD)
    assert found["prepared_earlier"] and states(client, STANDARD) == {"repair": "held"}


def test_an_approval_made_before_the_second_match_stands(demo):
    client, claims, store, crew, _ = demo
    client.post(f"/api/cases/{STANDARD}/prepared")
    repair = next(p["amount"] for p in view(client, STANDARD)["payments"] if p["kind"] == "repair")
    assert decide(client, STANDARD, "repair", "approve", repair).status_code == 204

    review = flagged(demo)

    # Linked for the investigator, and nothing on the claim is held, asked for or said to be on hold.
    assert review["claims"] == [case_id for case_id in RING if case_id != STANDARD] and review["matched"] == RING
    found = view(client, STANDARD)
    assert states(client, STANDARD) == {"repair": "approved"}
    assert not [line for line in condition(found)["evidence"] if line["source"] == hold.SOURCE]
    assert not [m for m in store.case(STANDARD)["messages"] if "siu_review" in m]
    assert not [step for step in found["steps"] if "on hold" in step["what"]]
    assert any("that approval stands" in step["what"] for step in found["steps"])
    linked = client.get("/api/reviews", headers=VICTOR).json()[0]["claims"]
    [stood] = [claim for claim in linked if claim["case_id"] == STANDARD]
    assert stood["held"] is False and stood["approved"]["amount"] == repair
    assert client.get(stood["pictures"][0]["url"] + "&width=344", headers=VICTOR).status_code == 200


def test_at_the_days_limit_no_agent_is_asked_and_the_match_alone_opens_the_review(demo):
    client, claims, store, crew, clock = demo
    for claim_id in RING[:2]:
        confirm(claims, store, claim_id)

    async def at_the_limit():
        model_use.current.set(model_use.ModelUse(store, clock, limit_usd=0))
        await siu_review.compare(RING[1], store, crew, clock)

    asyncio.run(at_the_limit())

    [review] = store.reviews()
    assert review["claims"] == RING[:2] and review["judged"] is False
    assert crew.fraud.calls == [] and crew.assistant.asked == []
    case = store.case(RING[1])
    assert case["messages"][-1]["paragraphs"][1] == siu_review.MESSAGE
    [held] = [step["reason"] for step in case["agent_log"] if step["action"] == "hold_estimate"]
    assert held.startswith("Today’s limit on model use is reached, so the comparison agent wasn’t asked")


def test_a_review_closed_while_the_messages_are_written_sends_none(demo):
    client, _, store, crew, clock = demo

    class ClosedMeanwhile(Assistant):
        async def write(self, what, case):
            for review in store.reviews():
                if review["status"] == "open":
                    siu_review.close_review(store, review["id"], "Victor Lam", "cleared", "Made up.", clock.now)
            return await super().write(what, case)

    crew.assistant = ClosedMeanwhile()
    client.headers.update(RENEE)
    run_control(client)
    client.headers.update(DANA)

    # The review sends nothing. A request the roof rule made earlier is the claim's own.
    sent = [m for case_id in RING for m in store.case(case_id)["messages"] if m.get("asks_for") == siu_review.ASKS_FOR]
    assert sent == []
    assert states(client, STANDARD) == {"repair": "waiting"}


@pytest.mark.parametrize("review_first", [False, True], ids=["the rule asks first", "the review asks first"])
def test_a_claim_in_a_review_is_asked_for_an_estimate_only_once(demo, review_first):
    client, claims, store, crew, clock = demo
    if review_first:  # the review opens before the claim has been worked
        for claim_id in RING[:2]:
            confirm(claims, store, claim_id)
        asyncio.run(siu_review.compare(STANDARD, store, crew, clock))
        asyncio.run(claim_run.work_claim(OVERCHARGED, store, crew))
        [review] = store.reviews()
    else:  # the demo control: each claim is worked, then compared
        review = flagged(demo)

    [asked] = [message for message in store.case(OVERCHARGED)["messages"] if message.get("estimate_request")]

    assert asked["siu_review"] == review["id"] and asked["not_sent"]
    assert ("2,800 sq ft" in asked["paragraphs"][1]) is not review_first
    [linked] = [claim for claim in client.get("/api/reviews", headers=VICTOR).json()[0]["claims"]
                if claim["case_id"] == OVERCHARGED]
    assert linked["second_estimate"] == {"at": asked["at"], "sent": False}
    said = [step["what"] for step in view(client, OVERCHARGED)["steps"]]
    assert any("doesn’t ask again" in what for what in said) is not review_first


def test_a_match_after_a_cleared_review_gets_its_own_which_counts_every_match(demo):
    client, claims, store, _, clock = demo
    for claim_id in RING[:2]:
        confirm(claims, store, claim_id)
    asyncio.run(siu_review.compare(RING[1], store, demo[3], clock))
    [first] = store.reviews()
    assert close(client, first, "cleared").status_code == 204

    confirm(claims, store, RING[2])
    asyncio.run(siu_review.compare(RING[2], store, demo[3], clock))

    second = next(review for review in store.reviews() if review["status"] == "open")
    assert second["claims"] == [RING[2]]
    assert second["evidence"].startswith("Three estimates from one contractor match line by line")
    shown = client.get("/api/reviews", headers=VICTOR).json()[0]
    assert [(claim["case_id"], claim["held"]) for claim in shown["claims"]] == [
        (RING[0], False), (RING[1], False), (RING[2], True)]


def test_a_policyholders_phone_carries_no_review_and_offers_no_photos_for_one(demo):
    client, claims, store, _, clock = demo
    confirm(claims, store, "CS-2026-00417")  # no sample claim with a phone is flagged, so a made-up request
    case = policyholder.request(store.case("CS-2026-00417"), clock.now.isoformat(), siu_review.MESSAGE,
                                asks_for=siu_review.ASKS_FOR)
    case["messages"][-1]["siu_review"] = "review-made-up"
    store.save_case(case)

    phone = client.get("/api/policyholder", headers=acting_as("policyholder")).json()["case"]

    assert phone["request"] is None and "review-made-up" not in json.dumps(phone)
    assert phone["messages"][-1]["paragraphs"][1] == siu_review.MESSAGE


def test_reset_clears_the_review(demo):
    client, _, store, _, _ = demo
    flagged(demo)

    client.post("/api/reset", headers=RENEE)

    assert store.reviews() == []
