"""The storm and the cases it opens, for the supervisor's and the adjuster's screens."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app import case_records, cases, claim_queue, photos, storm
from app.api.claims_system import claims_system
from app.connector import ClaimsSystem, imagery
from app.store.working_store import WorkingStore

router = APIRouter()

# A picture's address carries its version, so a browser can keep it for a year without asking again.
PICTURE_CACHE = "private, max-age=31536000, immutable"


def working_store(request: Request) -> WorkingStore:
    store = request.app.state.store
    if store is None:
        raise HTTPException(503, "The working store isn't set up here. Run azd up first.")
    return store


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
def case_list(store: WorkingStore = Depends(working_store)) -> list[dict]:
    """One line for each case, in the adjuster's queue order. A case's details and pictures are read when it is
    opened."""
    return claim_queue.lines(store.cases())


def picture_links(case: dict) -> list[dict]:
    """The case's pictures, each with its address."""
    address = f"/api/cases/{case['case_id']}/pictures"
    return [
        {**picture, "url": f"{address}/{picture['name']}?v={imagery.version(case['policy_id'], picture['name'])}"}
        for picture in case["pictures"]
    ]


@router.get("/cases/{case_id}")
def one_case(case_id: str, store: WorkingStore = Depends(working_store)) -> dict:
    """The case with what the adjuster's decision view needs: its records, its agents' steps and its place."""
    case = _case(store, case_id)
    shown = claim_queue.line(case)
    return {
        **case,
        **case_records.records(case),
        "pictures": picture_links(case),
        "steps": case_records.steps(case),
        **{key: shown[key] for key in ("status", "group", "urgency", "evidence")},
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
