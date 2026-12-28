"""The results view's numbers (app/results.py). Only reading."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app import results
from app.api.cases import acting_as, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter()


@router.get("/results")
def read_results(
    request: Request, claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> dict:
    who = acting_as(request)
    if who is None or who["role"] == "policyholder":
        raise HTTPException(403, "The results are for the insurer’s staff.")
    return results.summary(claims, store)
