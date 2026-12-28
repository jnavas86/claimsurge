"""The results view's numbers (capability 10): what this demo measured, what it read from the agents' log, and what
it assumes.

The decision view (web/src/decisionClock.ts) times the adjuster on each claim and sends the time so far with each
decision. That time is shown as measured and never used in the projection, which assumes its minutes. An adjuster who
changes an amount or sends a payment back leaves a test case for the agents. Nothing here decides anything, and only
ClaimSurge's own store is written to.
"""

import json
import logging
import math
import uuid
from datetime import datetime
from pathlib import Path

from app import claim_queue, sample_data
from app.connector import ClaimsSystem
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)

# Counted by scripts/summarize_image_test.py. Only the counts and the misses go to the web app, not the answer key.
IMAGE_TEST = Path(__file__).parent / "image_test.json"
ASSUMPTIONS = sample_data.DATA / "baseline-assumptions.json"
CHANGES = {"change": "changed the amount", "send_back": "sent back"}


def keep_decision(
    store: WorkingStore, case: dict, adjuster: str, at: str, *, kind: str, action: str, recommended: float | None,
    amount: float | None, reason: str, seconds: str | None,
) -> None:
    """Keeps what the results need from a decision that has just been saved: the time spent so far, and a correction
    as a test case. A problem here is logged, and never fails or undoes the decision."""
    try:
        spent = _seconds(seconds)
        if spent:
            _keep_time(store, case["case_id"], adjuster, at, spent)
        if action in CHANGES:
            _keep_correction(store, case, adjuster, at, payment=kind, action=CHANGES[action],
                             recommended_amount=recommended, amount=amount if action == "change" else None,
                             reason=reason.strip())
    except Exception:
        log.exception("Couldn't keep the results of the decision on %s.", case["case_id"])


def _seconds(sent: str | None) -> float | None:
    """The time the screen sent with a decision, or None when there's none or it can't be a real time."""
    try:
        seconds = float(sent)
    except (TypeError, ValueError):
        return None
    return round(seconds, 1) if math.isfinite(seconds) and 0 < seconds <= 86_400 else None


def _keep_time(store: WorkingStore, case_id: str, adjuster: str, at: str, seconds: float) -> None:
    """One record a claim, replaced at each decision, so it ends at the last one. Time is never taken back."""
    item_id = f"time-{case_id}"
    earlier = store.result(case_id, item_id)
    store.save_result({"id": item_id, "case_id": case_id, "type": "time", "adjuster": adjuster, "decided_at": at,
                       "seconds": max(seconds, earlier["seconds"] if earlier else 0)})


def _keep_correction(store: WorkingStore, case: dict, adjuster: str, at: str, **correction) -> None:
    """A test case: what the agents read and concluded, and what the adjuster did instead."""
    reading = next((entry for entry in reversed(case.get("agent_log", []))
                    if entry.get("agent") == "evidence" and entry.get("findings")), None)
    store.save_result({
        "id": f"correction-{uuid.uuid4().hex}", "case_id": case["case_id"], "type": "correction", "at": at,
        "adjuster": adjuster, **correction, "agents": {"checklist": case.get("checklist"), "reading": reading},
    })


def summary(claims: ClaimsSystem, store: WorkingStore) -> dict:
    """Everything the results view shows. A timed claim counts once nothing on it is waiting for a decision."""
    cases = {case["case_id"]: case for case in store.cases()}
    records = {claim["claim_id"]: claim for claim in claims.claims()}
    results = store.results()
    opened = _first_opened(store.access_log())
    timed = []
    for each in sorted((r for r in results if r["type"] == "time"), key=lambda r: r["decided_at"]):
        case_id = each["case_id"]
        since = opened.get(case_id)
        timed.append({
            "case_id": case_id,
            "seconds": each["seconds"],
            # From the access log and the decision's time: how long it was, not how long anyone worked on it.
            "open_seconds": since and int((datetime.fromisoformat(each["decided_at"])
                                           - datetime.fromisoformat(since)).total_seconds()),
            "still_waiting": case_id in cases
            and claim_queue.line(cases[case_id], records.get(case_id))["group"] == "ready",
        })
    counted = [each["seconds"] for each in timed if not each["still_waiting"]]
    costs = [cost for case in cases.values() if (cost := _model_cost(case)) > 0]
    assumptions = json.loads(ASSUMPTIONS.read_text(encoding="utf-8"))
    return {
        "timed": timed,
        "timed_minutes": sum(counted) / len(counted) / 60 if counted else None,
        "cost": {
            "claims": len(costs),
            "total_usd": round(sum(costs), 6),
            "per_claim_usd": sum(costs) / len(costs) if costs else None,
        },
        "corrections": [
            {key: each[key] for key in ("case_id", "at", "adjuster", "payment", "action", "recommended_amount",
                                        "amount", "reason")}
            for each in sorted((r for r in results if r["type"] == "correction"), key=lambda r: r["at"])
        ],
        "image_test": json.loads(IMAGE_TEST.read_text(encoding="utf-8")),
        "assumptions": {
            "steps": assumptions["steps"],
            "claimsurge_steps": assumptions["claimsurge_steps"],
            "inputs": assumptions["projection_inputs"],
        },
    }


def _first_opened(access_log: list[dict]) -> dict[str, str]:
    """When the desk adjuster first opened each claim. The log is oldest first."""
    first: dict[str, str] = {}
    for entry in access_log:
        if entry["outcome"] == "opened" and entry["role"] == "desk adjuster":
            first.setdefault(entry["case_id"], entry["at"])
    return first


def _model_cost(case: dict) -> float:
    """What the model calls on one claim cost, as the agents' log records them."""
    return sum(entry.get("cost_usd", 0) for entry in case.get("agent_log", []))
