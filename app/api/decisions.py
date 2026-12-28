"""The adjuster's decision on a claim (app/decisions.py). The only address that decides anything."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app import access, decisions, results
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
    # The guard on every address lets a policyholder into her own claim's pictures, so this asks again: only the
    # assigned adjuster decides. Who is asking comes from the header alone on anything but reading.
    who, now = acting_as(request), request.app.state.now()
    refused = access.refusal(case, who, now)
    if refused:
        refused = f"Only the adjuster assigned to {case_id} can decide it."
        access.record(store, case_id, who, now, refused)
        raise HTTPException(403, refused)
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
        recommended=recommended, amount=body.amount, reason=body.reason,
        seconds=request.headers.get("x-claimsurge-seconds"),
    )
