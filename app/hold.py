"""What an SIU review holds (capability 8): the repair estimate under review, never the policyholder. The checklist shows
the review under "Nothing looks wrong", and only a payment that relies on the estimate is held. A living-expense advance
relies on the policy, the policyholder's answer and the pictures, so it can still be approved. Ordinary code.

Each linked case carries what everyone on it may see of the review in case["siu_review"] (app/siu_review.py). The SIU's
notes stay in the review record.
"""

from app import checklist, deadline

OPEN, CLEARED, CONFIRMED = "open", "cleared", "confirmed"
HELD_KINDS = ("repair",)  # the payments that rely on the estimate
SOURCE = "SIU review"
MEANINGS = {
    OPEN: "An SIU review holds the repair estimate. It is never a reason to say no on its own.",
    CONFIRMED: "The SIU confirmed its finding on the repair estimate. The adjuster decides from other evidence.",
}


def status(case: dict) -> str | None:
    """"open", "confirmed" or "cleared", or None for a claim that was never under review."""
    review = case.get("siu_review")
    return review["status"] if review else None


def day(when: str) -> str:
    """A day such as "Jan 2", in Florida."""
    date = deadline.day(when)
    return f"{date:%b} {date.day}"


def applied(result: dict, case: dict) -> dict:
    """The checklist with the case's review on it. `without_review` keeps what that replaces, so clearing the review
    gives it back. A claim with no review, or a cleared one, gets the checklist as it was."""
    result = _lifted(result)
    review = case.get("siu_review")
    if not review or review["status"] == CLEARED:
        return result
    index = next(i for i, c in enumerate(result["conditions"]) if c["id"] == "nothing_looks_wrong")
    condition = result["conditions"][index]
    # What the evidence agent found wrong stays. Its "nothing is wrong" would contradict the review.
    kept = condition["evidence"] if condition["status"] != checklist.ESTABLISHED else []
    lines = [{"source": SOURCE, "detail": detail} for detail in (review["evidence"], _stands(review))]
    conditions = [*result["conditions"]]
    conditions[index] = {**condition, "status": checklist.UNSURE, "meaning": MEANINGS[review["status"]],
                         "evidence": [*kept, *lines]}
    ready = result["ready_for_decision"]
    if review["status"] == OPEN and ready == "full":  # the repair is what relied on the estimate
        ready = "advance" if any(payment["kind"] == "advance" for payment in result["payments"]) else "none"
    return {
        **result,
        "conditions": conditions,
        "labels": {**result["labels"], "evidence": checklist.INCOMPLETE},
        "ready_for_decision": ready,
        "without_review": {key: result[key] for key in ("conditions", "labels", "ready_for_decision")},
    }


def _lifted(result: dict) -> dict:
    before = result.get("without_review")
    return {**{key: value for key, value in result.items() if key != "without_review"}, **(before or {})}


def _stands(review: dict) -> str:
    if review["status"] == CONFIRMED:
        outcome = review["outcome"]
        return f"The SIU confirmed its finding on {day(outcome['at'])}: “{outcome['finding']}”"
    late = " It’s overdue, and the supervisor has been told." if review.get("escalated_at") else ""
    return (f"An SIU review is open, due {day(review['due_at'])}. The repair estimate from {review['contractor']} is on "
            f"hold until it ends.{late}")
