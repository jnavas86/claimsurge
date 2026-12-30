"""The adjuster's decisions (app/decisions.py): one payment of a claim, or a batch of advances, each approved as one of
her own. The only addresses that decide anything."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app import access, claim_queue, decisions, results, tour
from app.api.cases import acting_as, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem, ClaimsSystemError
from app.store.working_store import WorkingStore

router = APIRouter()


class Decision(BaseModel):
    kind: Literal["advance", "repair", "limit", "coverage"]
    action: Literal["approve", "change", "send_back"]
    amount: float | None = Field(None, allow_inf_nan=False)
    reason: str = Field("", max_length=500)


class Advance(BaseModel):
    case_id: str
    amount: float = Field(allow_inf_nan=False)  # as the list showed it


class Batch(BaseModel):
    advances: list[Advance] = Field(min_length=1, max_length=100)


@router.post("/cases/{case_id}/decisions", status_code=204)
def decide(
    case_id: str,
    body: Decision,
    request: Request,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
) -> None:
    case = store.case(case_id)
    if case is None:
        raise HTTPException(404, f"There is no case {case_id}.")
    who, now = acting_as(request), request.app.state.now()
    _only_the_assigned_adjuster(store, case, who, now)
    _decide(claims, store, case, who, now, body, request.headers.get("x-claimsurge-seconds"))


@router.post("/batch-approvals")
def approve_batch(
    body: Batch,
    request: Request,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
) -> dict:
    """Approves together the advances the adjuster was shown and didn't remove, each as if she had approved it alone.
    Nothing is approved unless she's assigned to every one and each is still as she saw it: a waiting advance of that
    amount that passes every check."""
    ids = [item.case_id for item in body.advances]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "A claim can be in a batch only once.")
    who, now = acting_as(request), request.app.state.now()
    records = {claim["claim_id"]: claim for claim in claims.claims()}
    cases, changed = [], []
    for item in body.advances:
        case = store.case(item.case_id)
        if case is None:
            changed.append(item.case_id)
            continue
        _only_the_assigned_adjuster(store, case, who, now)
        if not _still_offered(case, records.get(item.case_id), item.amount):
            changed.append(item.case_id)
        cases.append(case)
    if changed:
        raise HTTPException(
            409, f"Nothing was approved: {', '.join(changed)} changed since you saw the list. Check the list again."
        )
    approved = []
    for case, item in zip(cases, body.advances):
        advance = Decision(kind="advance", action="approve", amount=item.amount)
        try:
            _decide(claims, store, case, who, now, advance, seconds=None)
        except HTTPException as why:  # such as another click on the same claim at once
            if not approved:
                raise
            raise HTTPException(why.status_code, f"{', '.join(approved)} approved, then {case['case_id']} failed: "
                                                 f"{why.detail}") from why
        approved.append(case["case_id"])
    tour.note(store, "batch", now)  # nothing else records that they were approved together
    return {"approved": approved}


def _only_the_assigned_adjuster(store: WorkingStore, case: dict, who: dict | None, now: datetime) -> None:
    """Refuses anyone but the claim's assigned adjuster, and logs it. The guard on every address lets a policyholder
    into her own claim's pictures, so deciding asks again. Who is asking comes from the header alone on anything but
    reading."""
    refused = access.refusal(case, who, now)
    if refused:
        refused = f"Only the adjuster assigned to {case['case_id']} can decide it."
        access.record(store, case["case_id"], who, now, refused)
        raise HTTPException(403, refused)


def _still_offered(case: dict, record: dict | None, amount: float) -> bool:
    """True when the list would still offer this advance, at this amount, for a batch."""
    if record is None:
        return False
    advance = claim_queue.line(case, record)["advance"]
    return bool(advance) and advance["amount"] == amount and all(check["passed"] for check in advance["checks"])


def _decide(
    claims: ClaimsSystem, store: WorkingStore, case: dict, who: dict, now: datetime, body: Decision,
    seconds: str | None,
) -> None:
    """One decision, alone or in a batch: written to the claims system, then kept for the results view."""
    recommended = next((p["amount"] for p in decisions.proposed(case) if p["kind"] == body.kind), None)
    try:
        decisions.decide(claims, case, who["name"], body.kind, body.action, body.amount, body.reason)
    except decisions.NotAllowed as why:
        raise HTTPException(why.status, str(why))
    except ClaimsSystemError as why:  # such as two clicks at once
        raise HTTPException(409, str(why))
    # For the results view: how long the claim took, and a change or send-back kept as a test case.
    results.keep_decision(
        store, case, who["name"], now.isoformat(timespec="seconds"), kind=body.kind, action=body.action,
        recommended=recommended, amount=body.amount, reason=body.reason, seconds=seconds,
    )
