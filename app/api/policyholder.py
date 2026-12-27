"""The policyholder's phone view: their messages, their answer and the sample photos they can pick."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app import photos, policyholder, sample_data
from app.api.cases import PICTURE_CACHE, admit, picture_links, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter(prefix="/policyholder")


class Answer(BaseModel):
    damaged: bool
    livable: bool | None = None  # asked only when the home is damaged
    photos: list[str] = []


def _case(store: WorkingStore) -> dict | None:
    """The demo policyholder's case, once the first message is on it."""
    case = store.case(sample_data.claim_numbers()[policyholder.POLICY_ID])
    return case if case and case.get("messages") else None


def _view(case: dict) -> dict:
    """What the policyholder sees of their own case."""
    policy = case["policy"]
    return {
        "case_id": case["case_id"],
        "policy_id": case["policy_id"],
        "address": policy["address"],
        "town": policy["town"],
        "messages": case["messages"],
        "answer": case.get("answer"),
        "pictures": picture_links(case, "policyholder"),
        "sample_photos": [
            {
                **photo,
                "url": f"/api/policyholder/photos/{photo['name']}"
                f"?v={photos.version(case['policy_id'], photo['name'])}&as=policyholder",
            }
            for photo in photos.sample_photos(case["policy_id"])
        ],
    }


@router.get("")
def my_case(request: Request, store: WorkingStore = Depends(working_store)) -> dict:
    """The policyholder's case, or nothing before the storm has reached their home."""
    case = _case(store)
    if case:
        admit(request, case, "phone")
    return {"case": case and _view(case)}


@router.post("/answer")
def answer(
    body: Answer, claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> dict:
    """Confirms damage, which files the claim, or reports none, which closes the case."""
    case = _case(store)
    if case is None:
        raise HTTPException(404, "You have no case yet.")
    if case.get("answer"):
        raise HTTPException(409, "You have answered already.")
    if body.damaged and body.livable is None:
        raise HTTPException(422, "Say whether you can live in your home.")
    offered = {photo["name"]: photo for photo in photos.sample_photos(case["policy_id"])}
    if not set(body.photos) <= set(offered):
        raise HTTPException(422, "There is no such photo.")
    case = policyholder.answer(
        claims,
        store,
        case,
        damaged=body.damaged,
        livable=body.livable if body.damaged else None,
        photos=[offered[name] for name in dict.fromkeys(body.photos)] if body.damaged else [],
    )
    return {"case": _view(case)}


@router.get("/photos/{name}")
def sample_photo(
    request: Request, name: str, width: int, store: WorkingStore = Depends(working_store)
) -> Response:
    case = _case(store)
    if case:
        admit(request, case, "file")
    jpeg = photos.picture(policyholder.POLICY_ID, name, width)
    if jpeg is None:
        raise HTTPException(404, "There is no such photo.")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": PICTURE_CACHE})
