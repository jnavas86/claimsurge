"""The policyholder's phone view: their messages, their answer, the photos they're asked for and the sample photos they
can pick. Each demo policyholder with a phone sees only their own case. What they send starts the agents."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app import photos, policyholder, sample_data
from app.api.cases import PICTURE_CACHE, acting_as, admit, agent_team, picture_links, working_store
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

router = APIRouter(prefix="/policyholder")


class Answer(BaseModel):
    damaged: bool
    livable: bool | None = None  # asked only when the home is damaged
    photos: list[str] = []


class Photos(BaseModel):
    photos: list[str]


def _case(request: Request, store: WorkingStore) -> dict | None:
    """The case of the policyholder acting, or Marisol Vega's for anyone else, whom admit then refuses. None until the
    first message is on it."""
    who = acting_as(request)
    policy_id = policyholder.PHONES.get(who["id"] if who else None, policyholder.POLICY_ID)
    case = store.case(sample_data.claim_numbers()[policy_id])
    return case if case and case.get("messages") else None


def _view(request: Request, case: dict) -> dict:
    """What the policyholder sees of their own case."""
    policy, person = case["policy"], acting_as(request)["id"]  # admit has let them in
    every = {
        photo["name"]: {
            **photo,
            "url": f"/api/policyholder/photos/{photo['name']}"
            f"?v={photos.version(case['policy_id'], photo['name'])}&as={person}",
        }
        for photo in photos.all_photos(case["policy_id"])
    }
    sent = [photo["name"] for photo in (case.get("answer") or {}).get("photos", [])]
    wanted = policyholder.open_request(case)
    # What links a message to an SIU review stays with the insurer. A request for an estimate isn't answered with
    # photos.
    messages = [{key: value for key, value in message.items() if key != "siu_review"} for message in case["messages"]]
    if wanted and ("siu_review" in wanted or "estimate_request" in wanted):
        wanted = None
    return {
        "case_id": case["case_id"],
        "policy_id": case["policy_id"],
        "address": policy["address"],
        "town": policy["town"],
        "messages": [
            {**message, "photos": [every[name] for name in message.get("photos", sent) if name in every]}
            if message["from"] == "policyholder" else message
            for message in messages
        ],
        "answer": case.get("answer"),
        "pictures": picture_links(case, person),
        "sample_photos": [every[photo["name"]] for photo in photos.sample_photos(case["policy_id"])],
        "request": wanted and {
            "text": wanted["paragraphs"][1],  # the assistant's words
            "photos": [photo for name, photo in every.items() if name not in sent],
        },
        "working": request.app.state.work.busy(case["case_id"]),
    }


@router.get("")
def my_case(request: Request, store: WorkingStore = Depends(working_store)) -> dict:
    """The policyholder's case, or nothing before the storm has reached their home."""
    case = _case(request, store)
    if case:
        admit(request, case, "phone")
    return {"case": case and _view(request, case)}


@router.get("/working")
def still_working(request: Request, store: WorkingStore = Depends(working_store)) -> dict:
    """Whether the agents are still working on the case. The phone asks this while it waits, and it isn't logged as
    another open: it shows nothing of the claim."""
    case = _case(request, store)
    if case:
        admit(request, case, "phone", opens=False)
    return {"working": bool(case) and request.app.state.work.busy(case["case_id"])}


@router.post("/answer")
async def answer(
    request: Request,
    body: Answer,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
    team=Depends(agent_team),
) -> dict:
    """Confirms damage, which files the claim and starts the agents, or reports none, which closes the case."""
    case = _case(request, store)
    if case is None:
        raise HTTPException(404, "You have no case yet.")
    admit(request, case, "phone")
    if case.get("answer"):
        raise HTTPException(409, "You have answered already.")
    if body.damaged and body.livable is None:
        raise HTTPException(422, "Say whether you can live in your home.")
    offered = {photo["name"]: photo for photo in photos.sample_photos(case["policy_id"])}
    if not set(body.photos) <= set(offered):
        raise HTTPException(422, "There is no such photo.")
    case = await run_in_threadpool(  # filing the claim can be slow, so it doesn't hold up other requests
        policyholder.answer,
        claims,
        store,
        case,
        damaged=body.damaged,
        livable=body.livable if body.damaged else None,
        photos=[offered[name] for name in dict.fromkeys(body.photos)] if body.damaged else [],
    )
    if body.damaged and team:
        request.app.state.work.start(case["case_id"], store, team, "The policyholder confirmed damage.")
    return {"case": _view(request, case)}


@router.post("/photos")
async def send_photos(
    request: Request, body: Photos, store: WorkingStore = Depends(working_store), team=Depends(agent_team)
) -> dict:
    """Sends photos the assistant asked for, which starts the agents again."""
    case = _case(request, store)
    if case is None:
        raise HTTPException(404, "You have no case yet.")
    admit(request, case, "phone")
    if not policyholder.open_request(case):
        raise HTTPException(409, "No photos have been asked for.")
    sent = {photo["name"] for photo in case["answer"]["photos"]}
    left = {photo["name"]: photo for photo in photos.all_photos(case["policy_id"]) if photo["name"] not in sent}
    if not body.photos or not set(body.photos) <= set(left):
        raise HTTPException(422, "There is no such photo to send.")
    case = policyholder.send_photos(store, case, [left[name] for name in dict.fromkeys(body.photos)])
    if team:
        request.app.state.work.start(case["case_id"], store, team, "The requested photos arrived.")
    return {"case": _view(request, case)}


@router.get("/photos/{name}")
def sample_photo(
    request: Request, name: str, width: int, store: WorkingStore = Depends(working_store)
) -> Response:
    case = _case(request, store)
    if case:
        admit(request, case, "file")
    jpeg = photos.picture(case["policy_id"] if case else policyholder.POLICY_ID, name, width)
    if jpeg is None:
        raise HTTPException(404, "There is no such photo.")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": PICTURE_CACHE})
