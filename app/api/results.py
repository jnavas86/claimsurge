"""The results view's numbers (app/results.py). Only reading, apart from the guided tour's note that they were read."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app import results, tour
from app.api.cases import acting_as, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter()
# It lists claim numbers, amounts and reasons, so only the roles that work or supervise claims see it.
SEES_RESULTS = ("adjuster", "supervisor")


@router.get("/results")
def read_results(
    request: Request, claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> dict:
    who = acting_as(request)
    if who is None or who["id"] not in SEES_RESULTS:
        raise HTTPException(403, "The results are for the desk adjuster and the supervisor.")
    shown = results.summary(claims, store)
    tour.note(store, "results", request.app.state.now())
    return shown
