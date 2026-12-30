"""The guided tour's status (app/tour.py), for the panel. Only reading, and it shows nothing of any claim."""

from fastapi import APIRouter, Depends, Request

from app import tour
from app.api.cases import agent_team, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter()


@router.get("/tour")
def tour_status(
    request: Request,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
    team=Depends(agent_team),
) -> dict:
    agents = "off" if team is None else "stopped" if request.app.state.model_use.reached() else "ready"
    return tour.status(claims, store, agents=agents, working=request.app.state.work.working())
