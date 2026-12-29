"""The adjuster's queue (capability 5): the most urgent claims that are ready to decide come first."""

import math
from datetime import datetime

from app import batch, checklist, decisions, deadline, policyholder
from app.checklist import URGENCY
from app.connector import APPROVED

# The queue's parts, in order: claims ready to decide, claims not ready, claims not checked, claims sent back,
# claims decided, cases with no claim.
GROUPS = ("ready", "not_ready", "unchecked", "sent_back", "decided", "no_claim")


def checked(case: dict) -> bool:
    """True once the case has a labeled checklist and the evidence agent's latest run on it gave an answer."""
    runs = [entry for entry in case.get("agent_log", []) if entry.get("agent") == "evidence"]
    answered = bool(runs) and not runs[-1]["outcome"].startswith("No answer")
    return "labels" in (case.get("checklist") or {}) and answered


def line(case: dict, record: dict | None = None) -> dict:
    """What the adjuster's list shows about one case. Labels and what's ready come from a filed claim's checklist,
    and what's approved or sent back from the claim in the claims system (`record`)."""
    status = policyholder.status(case)
    result = case["checklist"] if status == "filed" and checked(case) else None
    payments = decisions.standing(case, record) if result else []
    made = record["decisions"] if record else []
    approved = [{"kind": d["kind"], "amount": d["amount"]} for d in made if d["outcome"] == APPROVED]
    held = [payment["kind"] for payment in payments if payment["state"] == "sent_back"]
    reasons = [d["reason"] for d in made if d["outcome"] == decisions.SENT_BACK and d["kind"] in held]
    advance = next((p for p in payments if p["kind"] == "advance" and p["state"] == "waiting"), None)
    # What still waits for a picture of why the home can't be lived in, until the advance is approved.
    advance_paid = any(d["kind"] == "advance" for d in approved)
    picture = None if advance_paid or result is None else result.get("advance_picture")
    if status != "filed":
        group = "no_claim"
    elif result is None:
        group = "unchecked"
    elif any(payment["state"] in ("waiting", "unpaid") for payment in payments):
        group = "ready"
    elif any(payment["state"] == "sent_back" for payment in payments):
        group = "sent_back"
    elif any(decided["kind"] in ("repair", "limit") for decided in approved) and picture != "needed":
        group = "decided"
    else:
        group = "not_ready"
    evidence = result and result["labels"]["evidence"]
    if result and picture != result.get("advance_picture"):  # an approved advance needs no picture any more
        evidence = checklist.evidence_label({c["id"]: c["status"] for c in result["conditions"]}, picture)
    first = case["policy"]["holder"].split()[0]
    return {
        "case_id": case["case_id"],
        "holder": case["policy"]["holder"],
        "address": case["policy"]["address"],
        "town": case["policy"]["town"],
        "storm": case["storm"],
        "imagery": bool(case["pictures"]),
        "status": status,
        "group": group,
        "urgency": result and result["labels"]["urgency"],
        "evidence": evidence,
        # What the advance waits for, beside the evidence label.
        "evidence_note": {"needed": f"advance waiting on {first}", "none": f"{first} has no photo"}.get(picture),
        "advance_picture": picture,
        "ready": result and result["ready_for_decision"],
        "amount": result and result["recommended_amount"],
        "why_no_amount": result and result["why_no_amount"],
        "waiting": [{"kind": p["kind"], "amount": p["amount"]} for p in payments if p["state"] in ("waiting", "unpaid")],
        # An advance waiting for a decision, with the checks that say whether it can be approved in a batch.
        "advance": advance and {
            "amount": advance["amount"],
            "source": advance["source"],
            "checks": batch.checks(case, advance["amount"]),
        },
        "approved": approved,
        "sent_back": reasons[-1] if reasons else None,
        # An SIU review on the claim (app/siu_review.py): its state, due date and whether it was escalated.
        "siu_review": case.get("siu_review") and {
            key: case["siu_review"][key] for key in ("status", "due_at", "escalated_at")
        },
        "simulated": bool((case.get("answer") or {}).get("simulated")),
        "prepared_earlier": case.get("prepared_earlier"),
    }


def lines(cases: list[dict], records: dict[str, dict] | None = None, now: datetime | None = None) -> list[dict]:
    """Every case's line, in queue order, with the count it's in and, with the app's clock (`now`), the days left to
    pay or deny it. Among claims as urgent as each other, the fewest days left come first, then the longest waiting.
    `records` are the claims system's claims, by claim number."""
    records = records or {}

    def order(pair):
        case, shown = pair
        urgency = URGENCY.index(shown["urgency"]) if shown["urgency"] else len(URGENCY)
        days = math.inf if shown["days_left"] is None else shown["days_left"]  # no clock running: last
        waiting_since = "" if shown["group"] == "no_claim" else case["answer"]["at"]
        return GROUPS.index(shown["group"]), urgency, days, waiting_since, shown["case_id"]

    shown = ((case, _listed(case, records.get(case["case_id"]), now)) for case in cases)
    return [each for _, each in sorted(shown, key=order)]


def _listed(case: dict, record: dict | None, now: datetime | None) -> dict:
    """A line as the list shows it. The clock runs on a filed claim until it's decided, and its notice day is made up
    when the claims system holds one apart from the filing."""
    shown = line(case, record)
    running = now and record and shown["status"] == "filed" and shown["group"] != "decided"
    return {
        **shown,
        "count": _count(case, shown["group"], shown["advance_picture"]),
        "days_left": deadline.days_left(record, now) if running else None,
        "notice_day": deadline.notice_day(record).isoformat() if running else None,
        "notice_made_up": bool(running and record.get("notice_received")),
    }


def _count(case: dict, group: str, picture: str | None) -> str | None:
    """Which of the four counts above the list the line is in, or None. Never more than one."""
    if group in ("ready", "sent_back", "decided"):
        return group
    asked = policyholder.status(case) == "open" or policyholder.open_request(case) or picture == "needed"
    return "waiting_on_policyholder" if asked else None

