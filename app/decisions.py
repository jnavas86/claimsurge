"""What an adjuster decides (capability 6): approve a proposed payment, change its amount, or send it back with a
reason. The decision and its documents are written to the claims system through the connector, and an approval asks
it to pay. Whether a payment is approved or paid is read back from there and nowhere else.

Only the decision address (app/api/decisions.py) calls decide(), for the assigned adjuster. No agent code does.
"""

from app import batch, hold, sample_data
from app.checklist import money
from app.claim_file import claim_documents
from app.connector import APPROVED, ClaimsSystem

SENT_BACK = "sent back"
# The policy's cover that caps a changed amount: living expenses for an advance, the home for the rest.
CAPS = {"advance": "coverage_d_living_expense", "repair": "coverage_a_dwelling", "limit": "coverage_a_dwelling"}
# The home is paid once: as its repair, or as the limit when it's destroyed.
THE_HOME = ("repair", "limit")


class NotAllowed(Exception):
    """A decision that can't be made as asked. The message says why, for the adjuster."""

    def __init__(self, why: str, status: int = 409):
        super().__init__(why)
        self.status = status


def home_approval(record: dict | None) -> dict | None:
    """The approval of the claim's repair, or of its limit, in the claims system's record of it."""
    return next((decision for decision in (record or {}).get("decisions", [])
                 if decision["kind"] in THE_HOME and decision["outcome"] == APPROVED), None)


def proposed(case: dict) -> list[dict]:
    """What the claim's checklist puts up for a decision, the fast payment first."""
    result = case.get("checklist") or {}
    if result.get("ready_for_decision") == "adjuster_review":
        return [{"kind": "coverage", "amount": None, "source": None, "rule": None, "working": []}]
    return result.get("payments", [])


def standing(case: dict, record: dict | None) -> list[dict]:
    """Each proposed payment with where it stands: "waiting", "held" while an SIU review holds the estimate it relies
    on, "sent_back", "approved", or "unpaid" when it's approved but the payment request didn't get through. A payment
    sent back waits again once the evidence agent has read the claim since."""
    decisions = record["decisions"] if record else []
    read = [entry.get("at") or entry["started_at"] for entry in case.get("agent_log", [])
            if entry.get("agent") == "evidence"]
    shown = []
    for payment in proposed(case):
        mine = [decision for decision in decisions if decision["kind"] in _same_as(payment["kind"])]
        approval = next((decision for decision in mine if decision["outcome"] == APPROVED), None)
        if approval:
            state = "unpaid" if _unpaid(record, approval) else "approved"
            payment = {**payment, "amount": approval["amount"]}
        elif hold.status(case) == hold.OPEN and payment["kind"] in hold.HELD_KINDS:
            state = "held"
        elif any(d["outcome"] == SENT_BACK and d["decided_at"] >= max(read, default="") for d in mine):
            state = "sent_back"
        else:
            state = "waiting"
        shown.append({**payment, "state": state})
    return shown


def _same_as(kind: str) -> tuple[str, ...]:
    return THE_HOME if kind in THE_HOME else (kind,)


def _unpaid(record: dict, approval: dict) -> bool:
    requested = any(payment["decision_id"] == approval["id"] for payment in record["payment_requests"])
    return approval["amount"] > 0 and not requested


def view(case: dict, record: dict | None) -> dict:
    """For the decision view: the proposed payments as they stand, and the decisions made, oldest first."""
    paid = {p["decision_id"]: p["requested_at"] for p in record["payment_requests"]} if record else {}
    return {
        "payments": standing(case, record),
        "decisions": [
            {**d, "payment_requested": d["id"] in paid, "payment_requested_at": paid.get(d["id"])}
            for d in (record["decisions"] if record else [])
        ],
    }


def _keep_to_the_hold(case: dict, kind: str, action: str) -> None:
    """An approval that relies on evidence under SIU review is refused (capability 8). Once the SIU confirms its finding,
    the adjuster decides from other evidence: the amount changes, or it goes back. A payment that doesn't rely on the
    estimate, such as a living-expense advance, is never touched."""
    if kind not in hold.HELD_KINDS or action == "send_back":
        return
    if hold.status(case) == hold.OPEN:
        raise NotAllowed(f"An SIU review holds the repair estimate, due {hold.day(case['siu_review']['due_at'])}. A "
                         "payment that doesn’t rely on it, such as an advance, can still be approved.")
    if hold.status(case) == hold.CONFIRMED and action == "approve":
        raise NotAllowed("The SIU confirmed its finding on this estimate, so it can’t be approved as it stands. Change "
                         "the amount to what other evidence supports, or send it back.")


def documents(case: dict, kind: str) -> list[str]:
    """The records behind a decision, as the claims system lists them."""
    sent = claim_documents(case)
    listed = [f"Policy record {case['policy_id']}", f"Storm data, {case['storm']}"]
    listed += [f"Picture from above, {picture['name'].removeprefix('aerial_')} the storm, taken {picture['taken']}"
               for picture in case["pictures"]]
    listed += [f"Policyholder’s photo: {photo['label']}" for photo in (case.get("answer") or {}).get("photos", [])]
    if sent.get("policyholder_statement"):
        listed.append("Policyholder’s statement")
    if kind == "advance":
        listed.append("Standard living-expense advance schedule")
    if kind == "repair" and sent.get("estimate_id"):
        estimate = sample_data.estimate(sent["estimate_id"])
        listed += [f"Repair estimate from {estimate['contractor']}, signed {estimate['signed_date']}", "Price list"]
    if kind == "repair" and hold.status(case) == hold.CONFIRMED:
        listed.append(f"SIU finding on the repair estimate, {hold.day(case['siu_review']['outcome']['at'])}")
    return listed + [f"Uploaded file: {upload['name']}" for upload in sent.get("uploads", [])]


def decide(
    claims: ClaimsSystem, case: dict, adjuster: str, kind: str, action: str, amount: float | None, reason: str
) -> None:
    """Records `adjuster`'s decision on one proposed payment. An approval also asks the claims system to pay it."""
    claim_id, reason = case["case_id"], reason.strip()
    record = claims.claim(claim_id)
    if record is None:
        raise NotAllowed("No claim has been filed for this case.")
    approved = next((d for d in record["decisions"] if d["kind"] in _same_as(kind) and d["outcome"] == APPROVED), None)
    if approved:
        if action == "approve" and amount == approved["amount"] and _unpaid(record, approved):
            claims.request_payment(claim_id, approved["id"])  # an earlier try recorded the approval, but not this
            return
        raise NotAllowed("That payment is already approved.")
    _keep_to_the_hold(case, kind, action)
    payment = next((payment for payment in proposed(case) if payment["kind"] == kind), None)
    if payment is None:
        raise NotAllowed("That isn’t waiting for your decision any more. Check the claim again.")
    if action != "approve" and not reason:
        raise NotAllowed("Give a reason.", 422)
    record_as = {"kind": kind, "adjuster": adjuster, "recommended": payment["amount"],
                 "documents": documents(case, kind)}
    if action == "send_back":
        claims.record_decision(claim_id, outcome=SENT_BACK, amount=0, reason=reason, **record_as)
        return
    if payment["amount"] is None:
        raise NotAllowed("A coverage question has no amount to approve. Send it back with a reason.")
    if action == "approve":
        if amount != payment["amount"]:
            raise NotAllowed("The recommendation changed. Check the new amount before you approve.")
        reason = ""
    else:
        cover = case["policy"][CAPS[kind]]
        amount = round(amount or 0, 2)
        if not 0 < amount <= cover:
            raise NotAllowed(f"Enter an amount above $0 and no more than {money(cover)}, the policy’s cover for it.", 422)
        if amount == payment["amount"]:
            raise NotAllowed("That is the recommended amount. Approve it instead.", 422)
    decision = claims.record_decision(
        claim_id, outcome=APPROVED, amount=amount, reason=reason,
        # Kept with an advance's approval, alone or in a batch (capability 6).
        checks=batch.passed(case, amount) if kind == "advance" else (), **record_as,
    )
    if amount > 0:  # nothing to pay when a repair comes to less than the deductible
        claims.request_payment(claim_id, decision["id"])
