"""The SIU's reviews (capability 8, app/siu_review.py): what the investigator sees and does, and what the supervisor is
told. Every time the investigator sees a review, each claim in it is logged as opened. Nothing here decides a claim."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app import access, case_records, decisions, estimate_match, siu_review
from app.api.cases import acting_as, picture_links, working_store
from app.api.claims_system import claims_system
from app.claim_file import claim_documents
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter()

NOT_YOURS = "SIU reviews are for the SIU investigator, and the supervisor sees only what they're told."


class Note(BaseModel):
    text: str = Field(max_length=1000)


class Outcome(BaseModel):
    outcome: Literal["cleared", "confirmed"]
    reason: str = Field("", max_length=1000)  # the finding when confirmed


@router.get("/reviews")
def reviews(
    request: Request, claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> list[dict]:
    """For the SIU investigator, every review with its claims and notes. For the supervisor, only the overdue and
    confirmed ones, without notes. Open reviews come first, then the newest."""
    who, now = acting_as(request), request.app.state.now()
    if not who or who["id"] not in ("siu", "supervisor"):
        _refuse(store, who, now, [each for review in store.reviews() for each in review["claims"]], NOT_YOURS)
    siu_review.escalate(store, now)
    every = sorted(store.reviews(), key=lambda review: review["opened_at"], reverse=True)
    every.sort(key=lambda review: review["status"] != "open")
    if who["id"] == "supervisor":
        return [_for_the_supervisor(review) for review in every
                if review["status"] == "confirmed" or (review["status"] == "open" and review["escalated_at"])]
    records = {claim["claim_id"]: claim for claim in claims.claims()}
    shown = [_for_the_investigator(review, store, records) for review in every]
    for review in every:
        for case_id in review["matched"]:
            access.record(store, case_id, who, now, None)
    return shown


@router.post("/reviews/{review_id}/notes", status_code=204)
def add_note(review_id: str, body: Note, request: Request, store: WorkingStore = Depends(working_store)) -> None:
    who = _investigator(request, store, review_id)
    _do(siu_review.add_note, store, review_id, who["name"], body.text, request.app.state.now())


@router.post("/reviews/{review_id}/outcome", status_code=204)
def record_outcome(review_id: str, body: Outcome, request: Request, store: WorkingStore = Depends(working_store)) -> None:
    """Clears the review, which lifts the hold, or confirms its finding, which goes to the adjuster and supervisor."""
    who = _investigator(request, store, review_id)
    _do(siu_review.close_review, store, review_id, who["name"], body.outcome, body.reason, request.app.state.now())


def _do(action, *arguments) -> None:
    try:
        action(*arguments)
    except siu_review.NotAllowed as why:
        raise HTTPException(why.status, str(why))


def _investigator(request: Request, store: WorkingStore, review_id: str) -> dict:
    who = acting_as(request)
    if who and who["id"] == "siu":
        return who
    review = store.review(review_id)
    _refuse(store, who, request.app.state.now(), review["claims"] if review else [],
            "Only the SIU investigator can work on a review.")


def _refuse(store: WorkingStore, who: dict | None, now, case_ids: list[str], why: str) -> None:
    for case_id in case_ids:
        access.record(store, case_id, who, now, why)
    raise HTTPException(403, why)


def _for_the_supervisor(review: dict) -> dict:
    outcome = review["outcome"]
    return {
        **{key: review[key] for key in
           ("id", "contractor", "status", "evidence", "opened_at", "due_at", "escalated_at")},
        "claims": review["matched"],  # every linked claim, as the evidence sentence counts them
        "finding": outcome["reason"] if review["status"] == "confirmed" else None,
        "decided_at": outcome and outcome["at"],
        "decided_by": outcome and outcome["by"],
    }


def _for_the_investigator(review: dict, store: WorkingStore, records: dict) -> dict:
    cases = [case for case_id in review["matched"] if (case := store.case(case_id))]
    return {
        **{key: value for key, value in review.items() if key not in ("case_id", "type", "claims", "matched")},
        "claims": [{**_claim(case, review, records.get(case["case_id"])), "held": case["case_id"] in review["claims"]}
                   for case in cases],
    }


def _claim(case: dict, review: dict, record: dict | None) -> dict:
    """One linked claim, with the evidence behind the review."""
    estimate = estimate_match.estimate_of(case)
    facts = estimate_match.facts(case)
    approved = decisions.home_approval(record)
    asked = next((m for m in reversed(case.get("messages", [])) if m.get("siu_review") == review["id"]), None)
    return {
        "case_id": case["case_id"],
        "holder": case["policy"]["holder"],
        "address": case["policy"]["address"],
        "town": case["policy"]["town"],
        "roof_sqft": facts["roof_sqft"],
        "charged_sqft": facts["charged_sqft"],
        "total": facts["total"],
        "signed_date": facts["signed_date"],
        "lines": [{key: line[key] for key in ("code", "description", "unit", "quantity", "unit_price")}
                  for line in estimate["lines"]],
        "house": facts["dwelling"],
        "photos_seen": facts["photos"],
        "statement": claim_documents(case).get("policyholder_statement") or None,
        "pictures": picture_links(case, "siu"),
        "photos": case_records.photo_links(case, "siu"),
        "approved": approved and {"amount": approved["amount"], "by": approved["decided_by"],
                                  "at": approved["decided_at"]},
        "second_estimate": asked and {"at": asked["at"], "sent": not asked.get("not_sent")},
    }
