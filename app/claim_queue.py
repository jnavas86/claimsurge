"""The adjuster's queue (capability 5): the most urgent claims that are ready to decide come first."""

from app import decisions, policyholder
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
    if status != "filed":
        group = "no_claim"
    elif result is None:
        group = "unchecked"
    elif any(payment["state"] in ("waiting", "unpaid") for payment in payments):
        group = "ready"
    elif any(payment["state"] == "sent_back" for payment in payments):
        group = "sent_back"
    elif any(decided["kind"] in ("repair", "limit") for decided in approved):
        group = "decided"
    else:
        group = "not_ready"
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
        "evidence": result and result["labels"]["evidence"],
        "ready": result and result["ready_for_decision"],
        "amount": result and result["recommended_amount"],
        "why_no_amount": result and result["why_no_amount"],
        "waiting": [{"kind": p["kind"], "amount": p["amount"]} for p in payments if p["state"] in ("waiting", "unpaid")],
        "approved": approved,
        "sent_back": reasons[-1] if reasons else None,
        "simulated": bool((case.get("answer") or {}).get("simulated")),
        "prepared_earlier": case.get("prepared_earlier"),
    }


def lines(cases: list[dict], records: dict[str, dict] | None = None) -> list[dict]:
    """Every case's line, in queue order. Among claims as urgent as each other, the longest waiting comes first.
    `records` are the claims system's claims, by claim number."""
    records = records or {}

    def order(pair):
        case, shown = pair
        urgency = URGENCY.index(shown["urgency"]) if shown["urgency"] else len(URGENCY)
        waiting_since = "" if shown["group"] == "no_claim" else case["answer"]["at"]
        return GROUPS.index(shown["group"]), urgency, waiting_since, shown["case_id"]

    shown = ((case, line(case, records.get(case["case_id"]))) for case in cases)
    return [each for _, each in sorted(shown, key=order)]

