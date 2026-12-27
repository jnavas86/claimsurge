"""Demo controls: the roles you can switch between, and reset."""

from fastapi import APIRouter, Request

from app import sample_data

router = APIRouter()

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
    if request.app.state.claims is not None:
        sample_data.restore(request.app.state.claims)
