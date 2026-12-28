"""The made-up starting data from data\\, and putting the claims system and the working store back to it."""

import json
import logging
from functools import cache
from pathlib import Path

from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

# The files of data\ uploaded with the app are these, storm.json, the pictures and sample photos, and the estimate,
# price, advance and prepared-claims files (.webappignore). The app never reads the benchmark answers.
DATA = Path(__file__).parents[1] / "data"
POLICIES = DATA / "policies.json"
SAMPLE_CLAIMS = DATA / "benchmark-claims.json"  # the claims as the app sees them, without the answers


def policies() -> list[dict]:
    return _read(POLICIES.name)["policies"]


def _read(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@cache
def sample_claims() -> dict[str, dict]:
    """The 20 sample claims as the app sees them, by policy."""
    claims = json.loads(SAMPLE_CLAIMS.read_text(encoding="utf-8"))["claims"]
    return {claim["policy_id"]: claim for claim in claims}


@cache
def claim_numbers() -> dict[str, str]:
    """The 20 sample claims' own numbers, by policy."""
    return {policy_id: claim["claim_id"] for policy_id, claim in sample_claims().items()}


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
