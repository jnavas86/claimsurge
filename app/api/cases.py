"""The storm and the cases it opens, for the supervisor's and the adjuster's screens."""

import os
from functools import cache

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from app import access, assistant_run, case_records, cases, claim_queue, claim_run, decisions, photos, prepared, siu_review, storm
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem, imagery
from app.settings import azure_credential
from app.store.working_store import WorkingStore

router = APIRouter()

# A picture's address carries its version, so a browser can keep it for a year without asking again.
PICTURE_CACHE = "private, max-age=31536000, immutable"


def working_store(request: Request) -> WorkingStore:
    store = request.app.state.store
    if store is None:
        raise HTTPException(503, "The working store isn't set up here. Run azd up first.")
    return store


@cache
def agent_team():
    """The agents setup published (tasks 11 and 12a), or None where Azure isn't set up."""
    endpoint, model = os.environ.get("FOUNDRY_PROJECT_ENDPOINT"), os.environ.get("FOUNDRY_MODEL")
    if not (endpoint and model):
        return None
    from app.agents import team  # on first use: Agent Framework slows the app's start

    return team.connect(endpoint, model, azure_credential())


def acting_as(request: Request) -> dict | None:
    """The made-up person the viewer is acting as: a header on the screens' requests. A picture's address says it with
    `as`, since an <img> can't send a header. Only reading takes that form, so another website can't make up a change
    with a link or a form."""
    in_address = request.query_params.get("as") if request.method == "GET" else None
    return access.person(request.headers.get("x-claimsurge-person") or in_address)


def admit(request: Request, case: dict, via: str, *, opens: bool = True) -> None:
    """Lets the person acting see the case, or refuses and says why. Each open of the case or the phone view is logged,
    and so is every refusal. Pictures and photos are part of that open. `opens` is False for a check that shows nothing
    of the claim, so only a refusal is logged."""
    who, now = acting_as(request), request.app.state.now()
    refused = access.refusal(case, who, now, via)
    if refused or (opens and via not in ("file", "evidence")):
        access.record(working_store(request), case["case_id"], who, now, refused)
    if refused:
        raise HTTPException(403, refused)


def only_a_named_person_changes(request: Request) -> None:
    """Refuses a change whose header doesn't say who is acting. main.py puts this on the whole app, so no button is
    missed, a later task's included. Another website can't add the header, so it can't press a button for anyone."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if access.person(request.headers.get("x-claimsurge-person")) is None:
        raise HTTPException(403, "Nothing was changed: the request didn’t say who is acting.")


def only_who_may_open(request: Request) -> None:
    """Checks every address with a case number in it. main.py puts this on the whole app, so none is missed."""
    case_id = request.path_params.get("case_id")
    if case_id is None:
        return
    case = working_store(request).case(case_id)
    if case is None:
        return  # the address's own code answers that there is no such case
    path = request.url.path
    if path.endswith(f"/cases/{case_id}"):
        via = "case"
    elif f"/cases/{case_id}/pictures/" in path or f"/cases/{case_id}/photos/" in path:
        via = "evidence"  # a picture or photo, which an SIU review's investigator may see too
    else:
        via = "file"
    admit(request, case, via)


def _status(claims: ClaimsSystem, store: WorkingStore) -> dict:
    path = storm.load()
    return {
        "name": path["name"],
        "landfall": path["landfall"],
        "category": path["category_at_landfall"],
        "homes_in_path": len(cases.homes_in_path(claims, path)),
        "cases": len(store.cases()),
    }


def _case(store: WorkingStore, case_id: str) -> dict:
    case = store.case(case_id)
    if case is None:
        raise HTTPException(404, f"There is no case {case_id}.")
    return case


@router.get("/storm")
def storm_status(
    claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> dict:
    return _status(claims, store)


@router.post("/storm")
def load_storm(
    claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> dict:
    """Opens a case for every home in the storm's path. Writes to the working store only."""
    cases.open_cases(claims, store)
    return _status(claims, store)


@router.get("/cases")
def case_list(
    request: Request, claims: ClaimsSystem = Depends(claims_system), store: WorkingStore = Depends(working_store)
) -> list[dict]:
    """One line for each claim assigned to the person acting, in the adjuster's queue order. No one else's is listed.
    A line says what work prepared earlier can still go on it. A case's details and pictures are read when it is
    opened."""
    who, now = acting_as(request), request.app.state.now()
    siu_review.escalate(store, now)
    every = store.cases()
    theirs = [case for case in every if access.refusal(case, who, now) is None]
    if every and not theirs:
        raise HTTPException(403, "No claims are assigned to you now.")
    records = {claim["claim_id"]: claim for claim in claims.claims()}
    lines = claim_queue.lines(theirs, records, now)
    by_id = {case["case_id"]: case for case in theirs}
    for line in lines:
        case_id = line["case_id"]
        line["prepared_version"] = None
        if not request.app.state.work.busy(case_id) and prepared.can_open(by_id[case_id], records.get(case_id)):
            version = claim_queue.line(prepared.with_work(by_id[case_id]))
            line["prepared_version"] = {key: version[key] for key in ("urgency", "waiting")}
    return lines


@router.post("/cases/{case_id}/prepared", status_code=204)
async def open_prepared(
    case_id: str,
    request: Request,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
    team=Depends(agent_team),
) -> None:
    """Puts the work the same agents did before the demo on the claim, for its adjuster. Its estimate is then compared
    with the other claims', which a claim worked alone couldn't be."""

    def open_it() -> bool:
        case = _case(store, case_id)
        admit(request, case, "case", opens=False)  # the guard on every address would let in the policyholder's phone
        if case.get("prepared_earlier"):
            return False
        if request.app.state.work.busy(case_id) or not prepared.can_open(case, claims.claim(case_id)):
            raise HTTPException(409, f"{case_id} has work of its own in this demo, so it keeps it.")
        prepared.open_on(claims, store, case)
        return True

    if await run_in_threadpool(open_it) and team and team.fraud:
        request.app.state.work.compare(case_id, store, team)


def picture_links(case: dict, person: str = "adjuster") -> list[dict]:
    """The case's pictures, each with its address. The address says who is looking, since an <img> can't."""
    address = f"/api/cases/{case['case_id']}/pictures"
    return [
        {
            **picture,
            "url": f"{address}/{picture['name']}?v={imagery.version(case['policy_id'], picture['name'])}&as={person}",
        }
        for picture in case["pictures"]
    ]


def case_view(case_id: str, request: Request, claims: ClaimsSystem, store: WorkingStore) -> dict:
    """The case with what the adjuster's decision view needs: its records, its agents' steps and what they're doing
    now, its place, the decisions on it and the questions asked about it."""
    working = request.app.state.work.busy(case_id)  # asked first, so "not working" means the log is complete
    case = _case(store, case_id)
    record = claims.claim(case_id)
    shown = claim_queue.line(case, record)
    return {
        **case,
        **case_records.records(case),
        "pictures": picture_links(case),
        "steps": case_records.steps(case),
        "working": working,
        "now": case_records.now_doing(case) if working else None,
        **decisions.view(case, record),
        **{key: shown[key] for key in ("status", "group", "urgency", "evidence", "evidence_note")},
        "filed_at": record["filed_at"] if record else None,
        "askable": claim_run.askable(case),
        "conversation": assistant_run.conversation(case),
    }


@router.get("/cases/{case_id}")
def one_case(
    case_id: str,
    request: Request,
    claims: ClaimsSystem = Depends(claims_system),
    store: WorkingStore = Depends(working_store),
) -> dict:
    siu_review.escalate(store, request.app.state.now())
    return case_view(case_id, request, claims, store)


@router.get("/cases/{case_id}/progress")
def case_progress(
    case_id: str, request: Request, after: int = Query(0, ge=0), store: WorkingStore = Depends(working_store)
) -> dict:
    """The agents' steps after the first `after`, and what they're doing now. The decision view asks while it's open,
    so this isn't logged as another open. A refusal is, and only the assigned adjuster gets it."""
    working = request.app.state.work.busy(case_id)
    case = _case(store, case_id)
    admit(request, case, "case", opens=False)  # the guard on every address would let in the policyholder's phone
    steps = case_records.steps(case)
    return {
        "working": working,
        "now": case_records.now_doing(case) if working else None,
        "steps": steps[after:],
        "count": len(steps),
    }


@router.get("/cases/{case_id}/photos/{name}")
def case_photo(case_id: str, name: str, width: int, store: WorkingStore = Depends(working_store)) -> Response:
    """A photo the policyholder sent on this case."""
    case = _case(store, case_id)
    jpeg = None
    if name in {photo["name"] for photo in (case.get("answer") or {}).get("photos", [])}:
        jpeg = photos.picture(case["policy_id"], name, width)
    if jpeg is None:
        raise HTTPException(404, "There is no such photo.")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": PICTURE_CACHE})


@router.get("/cases/{case_id}/pictures/{name}")
def case_picture(case_id: str, name: str, width: int, store: WorkingStore = Depends(working_store)) -> Response:
    case = _case(store, case_id)
    jpeg = None
    if name in {picture["name"] for picture in case["pictures"]}:
        jpeg = imagery.picture(case["policy_id"], name, width)
    if jpeg is None:
        raise HTTPException(404, "There is no such picture.")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": PICTURE_CACHE})
