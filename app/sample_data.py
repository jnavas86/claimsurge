"""The made-up starting data from data\\, and putting the claims system back to it."""

import json
import logging
from pathlib import Path

from app.connector import ClaimsSystem

# Only this file of data\ is uploaded with the app (.webappignore). The app never reads the benchmark answers.
POLICIES = Path(__file__).parents[1] / "data" / "policies.json"


def policies() -> list[dict]:
    return json.loads(POLICIES.read_text(encoding="utf-8"))["policies"]


def load(claims: ClaimsSystem) -> None:
    claims.load_policies(policies())


def load_at_startup(claims: ClaimsSystem) -> None:
    """Loads the sample policies. A failure is logged and doesn't stop the app: reset tries again."""
    try:
        load(claims)
    except Exception:
        logging.getLogger(__name__).exception("Couldn't load the sample policies into the claims system.")


def restore(claims: ClaimsSystem) -> None:
    """The starting state: the sample policies, and no claims yet."""
    claims.clear_claims()
    load(claims)
