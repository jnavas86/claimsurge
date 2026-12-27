"""Demo controls: the roles you can switch between, reset, and the sample policyholders' answers."""

import asyncio
import os
from functools import cache

from fastapi import APIRouter, Depends, HTTPException, Request

from app import demo_answers, sample_data
from app.api.cases import working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.settings import azure_credential
from app.store.working_store import WorkingStore

router = APIRouter()
# The demo control works on one claim at a time, so no claim is answered or checked twice.
one_at_a_time = asyncio.Lock()

# The made-up person behind each role. The policyholder and adjuster match the approved design.
ROLES = [
    {"id": "policyholder", "role": "policyholder", "name": "Marisol Vega"},
    {"id": "adjuster", "role": "desk adjuster", "name": "Dana Whitfield"},
    {"id": "supervisor", "role": "supervisor", "name": "Renee Okafor"},
    {"id": "siu", "role": "SIU investigator", "name": "Victor Lam"},
]


@router.get("/roles")
def roles() -> list[dict[str, str]]:
    return ROLES


@router.post("/reset", status_code=204)
def reset(request: Request) -> None:
    """Puts the sample data back to its starting state. Each task that stores data restores it here."""
    sample_data.restore(request.app.state.claims, request.app.state.store)


@cache
def evidence_agent():
    """The evidence agent that setup published (task 11), or None where Azure isn't set up."""
    endpoint, model = os.environ.get("FOUNDRY_PROJECT_ENDPOINT"), os.environ.get("FOUNDRY_MODEL")
    if not (endpoint and model):
        return None
    from app.agents.evidence import EvidenceAgent  # on first use: Agent Framework slows the app's start

    return EvidenceAgent(endpoint, model, azure_credential())


@router.get("/demo/sample-answers")
def sample_answers(store: WorkingStore = Depends(working_store), reader=Depends(evidence_agent)) -> dict:
    return {"connected": reader is not None, **demo_answers.summary(store)}


@router.post("/demo/sample-answers")
async def next_sample_answer(
    after: str = "",
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
    reader=Depends(evidence_agent),
) -> dict:
    """Answers for, and checks, the next claim after case `after`. The screen calls this once for each claim, so it
    can show the progress. No claim left gives {"claim": null}."""
    if reader is None:
        raise HTTPException(503, "The evidence agent isn't connected here.")
    async with one_at_a_time:
        left = await asyncio.to_thread(demo_answers.pending, store, after)
        if not left:
            return {"claim": None}
        case = left[0]
        try:
            answered = await demo_answers.work_on(claims, store, reader, case)
        except Exception:
            if await asyncio.to_thread(store.case, case["case_id"]) is None:  # reset while the agent was working
                return {"claim": None}
            raise
    return {"claim": {"case_id": case["case_id"], "holder": case["policy"]["holder"], "answered": answered}}
