"""The adjuster's questions about the claim she has open (app/assistant_run.py)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app import access, assistant_run, decisions, model_use
from app.api.cases import acting_as, agent_team, case_view, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter()


class Question(BaseModel):
    question: str = Field(max_length=500)


@router.post("/cases/{case_id}/questions")
async def ask(
    case_id: str,
    body: Question,
    request: Request,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
    team=Depends(agent_team),
) -> dict:
    """Answers the assigned adjuster's question, and returns the claim as it now stands, with the conversation.
    `changed` is True when it asked for something, so the list of claims is read again too."""
    case = store.case(case_id)
    if case is None:
        raise HTTPException(404, f"There is no case {case_id}.")
    # The guard on every address lets a policyholder into her own claim's pictures, so this asks again, as a decision
    # does. Who is asking comes from the header alone.
    who, now = acting_as(request), request.app.state.now()
    if access.refusal(case, who, now):
        why = f"Only the adjuster assigned to {case_id} can ask about it."
        access.record(store, case_id, who, now, why)
        raise HTTPException(403, why)
    question = body.question.strip()
    if not question:
        raise HTTPException(422, "Type a question first.")
    if team is None or team.adjuster is None:
        raise HTTPException(503, "The assistant isn’t connected here.")
    try:
        turn = await assistant_run.ask(
            case_id, store, team, request.app.state.work, who, question,
            lambda case: decisions.view(case, claims.claim(case_id)), now,
        )
    except assistant_run.NoAnswer:
        raise HTTPException(502, "The assistant gave no answer.")
    except assistant_run.Stopped:
        raise HTTPException(429, model_use.STOPPED)
    except assistant_run.Reset:
        raise HTTPException(409, "The demo was reset while the assistant was working.")
    return {"case": case_view(case_id, request, claims, store), "changed": bool(turn["actions"])}
