"""Demo controls: the roles you can switch between, reset, and the sample policyholders' answers."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app import demo_answers, model_use, sample_data
from app.access import ROLES
from app.api.cases import agent_team, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter()


@router.get("/roles")
def roles() -> list[dict[str, str]]:
    return ROLES


@router.post("/reset", status_code=204)
async def reset(request: Request) -> None:
    """Puts the sample data back to its starting state. Each task that stores data restores it here."""
    await request.app.state.work.stop()  # so no run writes into the fresh data
    await run_in_threadpool(sample_data.restore, request.app.state.claims, request.app.state.store)


@router.get("/demo/sample-answers")
def sample_answers(request: Request, store: WorkingStore = Depends(working_store), team=Depends(agent_team)) -> dict:
    return {
        "connected": team is not None,
        "limit_reached": request.app.state.model_use.reached(),
        **demo_answers.summary(store),
    }


@router.post("/demo/sample-answers")
async def next_sample_answer(
    request: Request,
    after: str = "",
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
    team=Depends(agent_team),
) -> dict:
    """Works the claims, a few side by side, and answers with the next one done. The screen calls this once for each
    claim, with `after` the last one it got, so it can show the progress. No claim left gives {"claim": null}."""
    if team is None:
        raise HTTPException(503, "The agents aren't connected here.")
    if request.app.state.model_use.reached():
        raise HTTPException(429, model_use.STOPPED)
    return {"claim": await request.app.state.control.next(claims, store, team, restart=not after)}
