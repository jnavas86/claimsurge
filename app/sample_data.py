"""The made-up starting data from data\\, and putting the claims system and the working store back to it."""

import json
import logging
from functools import cache
from pathlib import Path

from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

# The files of data\ uploaded with the app are these, storm.json, the pictures and the advance, price and
# estimate files (.webappignore). The app never reads the benchmark answers.
DATA = Path(__file__).parents[1] / "data"
POLICIES = DATA / "policies.json"
SAMPLE_CLAIMS = DATA / "benchmark-claims.json"  # the claims as the app sees them, without the answers


def policies() -> list[dict]:
    return _read(POLICIES.name)["policies"]


def _read(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@cache
def _sample_claims() -> dict[str, dict]:
    claims = json.loads(SAMPLE_CLAIMS.read_text(encoding="utf-8"))["claims"]
    return {claim["claim_id"]: claim for claim in claims}


@cache
def claim_numbers() -> dict[str, str]:
    """The 20 sample claims' own numbers, by policy."""
    return {claim["policy_id"]: claim_id for claim_id, claim in _sample_claims().items()}


def sample_claim(claim_id: str) -> dict | None:
    """What the made-up policyholder sent for one of the 20 sample claims."""
    return _sample_claims().get(claim_id)


def photo(claim_id: str, name: str) -> bytes:
    """A made-up sample photo, such as "Living room ceiling"."""
    return (DATA / "images" / claim_id / f"photo_{name.lower().replace(' ', '-')}.jpg").read_bytes()


@cache
def estimate(estimate_id: str) -> dict:
    return next(e for e in _read("estimates.json")["estimates"] if e["estimate_id"] == estimate_id)


@cache
def price_list() -> dict[str, dict]:
    return {item["code"]: item for item in _read("price-list.json")["items"]}


@cache
def advance_schedule() -> dict:
    return _read("advance-schedule.json")


def load(claims: ClaimsSystem) -> None:
    claims.load_policies(policies())


def load_at_startup(claims: ClaimsSystem) -> None:
    """Loads the sample policies. A failure is logged and doesn't stop the app: reset tries again."""
    try:
        load(claims)
    except Exception:
        logging.getLogger(__name__).exception("Couldn't load the sample policies into the claims system.")


def restore(claims: ClaimsSystem | None, store: WorkingStore | None) -> None:
    """The starting state: the sample policies, no claims and no cases."""
    if claims is not None:
        claims.clear_claims()
        load(claims)
    if store is not None:
        store.clear()
