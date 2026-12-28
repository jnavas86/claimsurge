"""The adjuster's queue (capability 5): the most urgent claims that are ready to decide come first."""

from app import policyholder
from app.checklist import URGENCY

# The queue's parts, in order: claims ready to decide, claims not ready, claims not checked, cases with no claim.
GROUPS = ("ready", "not_ready", "unchecked", "no_claim")


def checked(case: dict) -> bool:
    """True once the case has a labeled checklist and the evidence agent's latest run on it gave an answer."""
    runs = [entry for entry in case.get("agent_log", []) if entry.get("agent") == "evidence"]
    answered = bool(runs) and not runs[-1]["outcome"].startswith("No answer")
    return "labels" in (case.get("checklist") or {}) and answered


def line(case: dict) -> dict:
    """What the adjuster's list shows about one case. Labels and what's ready come from a filed claim's checklist."""
    status = policyholder.status(case)
    result = case["checklist"] if status == "filed" and checked(case) else None
    if status != "filed":
        group = "no_claim"
    elif result is None:
        group = "unchecked"
    else:
        group = "not_ready" if result["ready_for_decision"] == "none" else "ready"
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
        "simulated": bool((case.get("answer") or {}).get("simulated")),
    }


def lines(cases: list[dict]) -> list[dict]:
    """Every case's line, in queue order. Among claims as urgent as each other, the longest waiting comes first."""

    def order(pair):
        case, shown = pair
        urgency = URGENCY.index(shown["urgency"]) if shown["urgency"] else len(URGENCY)
        waiting_since = "" if shown["group"] == "no_claim" else case["answer"]["at"]
        return GROUPS.index(shown["group"]), urgency, waiting_since, shown["case_id"]

    return [shown for _, shown in sorted(((case, line(case)) for case in cases), key=order)]
