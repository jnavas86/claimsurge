"""SIU reviews (capability 8). When a rule finds repair estimates from one contractor that match line by line
(app/estimate_match.py), the fraud agent judges them (app/agents/fraud.py). If it asks for a review, or gives no answer,
one flag opens listing the linked claims: their repair payments are held (app/hold.py) and each policyholder is asked
for a second estimate. A claim that matches later joins it without another model call. The SIU investigator clears or
confirms it, and one still open at its due date is escalated to the supervisor.

The review record, with the investigator's notes, is kept in the working store apart from the cases. Each linked case
carries only what the adjuster may see. Nothing here approves, denies or pays, and nothing reaches the claims system.
The words it puts on screens describe the evidence, never a suspicion about anyone.
"""

import asyncio
import re
import threading
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from app import access, claim_run, estimate_match, hold, policyholder
from app.hold import CLEARED, CONFIRMED, OPEN
from app.store.working_store import WorkingStore

if TYPE_CHECKING:  # the team loads Agent Framework, which would slow the app's start
    from app.agents.team import Team

# Made up, so a review ends inside each linked sample claim's 60 days to pay or deny (decisions.md).
DUE_AFTER = timedelta(days=5)
ADJUSTER = access.person("adjuster")["name"]
SUPERVISOR = access.person("supervisor")["name"]
ASKS_FOR = "a second estimate for the repair from a different contractor"
REQUEST = f"{ASKS_FOR}, because the claim needs more review before an adjuster can decide on the repair"
# Said instead when the policyholder assistant gives no answer, or words that don't belong in a message.
MESSAGE = ("Could you get a second estimate for the repair from a different contractor? Your claim needs more review "
           "before an adjuster, a person, can decide on the repair.")
# A suspicion about someone, in place of the evidence. An agent's words with any of these aren't shown.
ACCUSING = re.compile(r"fraud|scam|fake|false|forge|forging|inflat|dishonest|suspic|suspect|collu|decei|decept|cheat|"
                      r"guilt|crim|staged|wrongdoing|scheme|misrepresent", re.IGNORECASE)
_escalating = threading.Lock()


class NotAllowed(Exception):
    """Something the investigator can't do as asked. The message says why."""

    def __init__(self, why: str, status: int = 409):
        super().__init__(why)
        self.status = status


async def compare(case_id: str, store: WorkingStore, team: "Team", now: Callable[[], datetime]) -> None:
    """The check after a claim is worked (app/work.py runs one at a time). Without another filed claim whose estimate
    matches this one's, it does nothing, and calls no model."""
    case = store.case(case_id)
    if team.fraud is None or case is None or case.get("siu_review") or policyholder.status(case) != "filed":
        return
    others = estimate_match.matching(case, [each for each in store.cases() if policyholder.status(each) == "filed"])
    if not others:
        return
    run = claim_run._Run(case_id, store, team)
    matched = {other["case_id"] for other in others}
    joined = next((r for r in store.reviews() if r["status"] == OPEN and matched & set(r["claims"])), None)
    if joined:
        said = "Its estimate matches the ones under SIU review, so it joined that review."
        await _hold(store, team, joined, {case_id: run}, "join_review", said, now)
        return

    contractor = estimate_match.estimate_of(case)["contractor"]
    group = sorted([case, *others], key=lambda each: each["case_id"])
    found = f"{len(others)} from {contractor} match{'es' if len(others) == 1 else ''} it line by line"
    run.rule("compare_estimates", f"Compared the repair estimate with the other claims’: {found}.", at=_iso(now()))
    judged = await team.fraud.judge(contractor, [estimate_match.facts(each) for each in group])
    group = [store.case(each["case_id"]) for each in group]
    if None in group:  # reset while the agent was judging
        return
    review_it = judged.judgment is None or judged.judgment.verdict == "review"
    reason = shown_reason(judged.judgment.reason, group) if judged.judgment else ""
    run.add({
        "agent": "comparison", "decided_by": "agent", "action": "ask_review" if review_it else "no_review",
        "asked": "Judge whether the matching estimates need an SIU review.",
        "reason": reason or estimate_match.evidence(group), "at": _iso(now()), **judged.log,
    })
    if not review_it:
        return
    review = {
        "id": f"review-{uuid.uuid4().hex[:8]}", "contractor": contractor, "claims": [], "status": OPEN,
        "opened_at": _iso(now()), "due_at": _iso(now() + DUE_AFTER), "escalated_at": None, "evidence": "",
        "reason": reason, "judged": judged.judgment is not None, "notes": [], "outcome": None,
    }
    runs = {each["case_id"]: run if each["case_id"] == case_id else claim_run._Run(each["case_id"], store, team)
            for each in group if not each.get("siu_review")}
    said = ("The comparison agent asked for an SIU review." if judged.judgment else
            "The comparison agent gave no answer, so an SIU review is open for a person to look.")
    await _hold(store, team, review, runs, "hold_estimate", said, now)


async def _hold(store: WorkingStore, team: "Team", review: dict, runs: dict, action: str, said: str,
                now: Callable[[], datetime]) -> None:
    """Puts claims into a review: holds their estimates, logs why on each, and asks for a second estimate."""
    review["claims"] = sorted({*review["claims"], *runs})
    review["evidence"] = estimate_match.evidence([store.case(each) for each in review["claims"]])
    store.save_review(review)
    show(store, review)
    due = hold.day(review["due_at"])
    for run in runs.values():
        run.rule(action, f"{said} The repair estimate is on hold, and the review is due {due}.",
                 evidence=review["evidence"], siu_review=review["id"], at=_iso(now()))
    await _ask_for_second_estimates(store, team, review, list(runs.values()), now)


async def _ask_for_second_estimates(store: WorkingStore, team: "Team", review: dict, runs: list,
                                    now: Callable[[], datetime]) -> None:
    """Independent evidence, so each claim keeps moving. The policyholder assistant words the request."""
    asking = []
    for run in runs:
        if policyholder.open_request(store.case(run.case_id)):
            run.rule("wait_for_reply", "A message to the policyholder is still unanswered, so no second estimate was "
                                       "asked for.", at=_iso(now()))
        else:
            asking.append(run)
    # Past the claim's four specialist calls, the rules word it themselves.
    callers = [run for run in asking
               if claim_run.specialist_calls(store.case(run.case_id)) < claim_run.SPECIALIST_CALLS]
    written = await asyncio.gather(*(team.assistant.write(REQUEST, store.case(run.case_id)) for run in callers))
    replies = {run.case_id: reply for run, reply in zip(callers, written)}
    for run in asking:
        case = store.case(run.case_id)
        if case is None:  # reset while the assistant was writing
            continue
        reply = replies.get(run.case_id)
        words = reply.message if reply and reply.message and _for_a_policyholder(reply.message) else MESSAGE
        case = policyholder.request(case, _iso(now()), words, asks_for=ASKS_FOR)
        case["messages"][-1]["siu_review"] = review["id"]
        store.save_case(case)
        marked = " Marked as not really sent." if case["messages"][-1].get("not_sent") else ""
        came_back = f"Message on the case: \"{words}\"{marked}"
        if reply:
            run.add({
                "agent": "policyholder_assistant", "decided_by": "rule", "action": "write_message",
                "asked": ASKS_FOR, "reason": "Ask for independent evidence while the SIU reviews.",
                "came_back": came_back, "siu_review": review["id"], "at": _iso(now()), **reply.log,
            })
        else:
            run.rule("ask_second_estimate", came_back, siu_review=review["id"], at=_iso(now()))


def show(store: WorkingStore, review: dict) -> None:
    """Puts what the adjuster may see of the review on each linked case, with its hold on the checklist. The notes, and
    why a review was cleared, stay with the SIU."""
    outcome = review["outcome"]
    public = {key: review[key] for key in
              ("id", "status", "contractor", "opened_at", "due_at", "escalated_at", "evidence")}
    public["outcome"] = outcome and {
        "at": outcome["at"], "by": outcome["by"],
        **({"finding": outcome["reason"]} if review["status"] == CONFIRMED else {}),
    }
    for case_id in review["claims"]:
        case = store.case(case_id)
        if case is None:
            continue
        case["siu_review"] = public
        if case.get("checklist"):
            case["checklist"] = hold.applied(case["checklist"], case)
        store.save_case(case)


def add_note(store: WorkingStore, review_id: str, who: str, text: str, now: datetime) -> None:
    review = _review(store, review_id)
    if not text.strip():
        raise NotAllowed("Write the note first.", 422)
    review["notes"].append({"at": _iso(now), "by": who, "text": text.strip()})
    store.save_review(review)


def close_review(store: WorkingStore, review_id: str, who: str, outcome: str, reason: str, now: datetime) -> None:
    """The investigator clears the review or confirms its finding. Neither approves or pays anything."""
    review = _review(store, review_id)
    if review["status"] != OPEN:
        raise NotAllowed("This review is already closed.")
    if not reason.strip():
        raise NotAllowed("Write the finding first." if outcome == CONFIRMED else "Say why you’re clearing it.", 422)
    review["status"] = outcome
    review["outcome"] = {"at": _iso(now), "by": who, "reason": reason.strip()}
    store.save_review(review)
    show(store, review)
    if outcome == CLEARED:
        action, said = "lift_hold", "The SIU cleared the review, so the hold on the repair estimate is lifted."
    else:
        action = "send_finding"
        said = f"Sent the SIU’s finding to {ADJUSTER}, the adjuster, and {SUPERVISOR}, the supervisor."
    _log(store, review, action, said, now)


def escalate(store: WorkingStore, now: datetime) -> None:
    """A review still open at its due date goes to the supervisor, once. No timer runs: whoever reads the claims or the
    reviews after that date finds it."""
    with _escalating:
        for review in store.reviews():
            if review["status"] != OPEN or review["escalated_at"] or now < datetime.fromisoformat(review["due_at"]):
                continue
            review["escalated_at"] = _iso(now)
            store.save_review(review)
            show(store, review)
            _log(store, review, "escalate_review",
                 f"Escalated to {SUPERVISOR}, the supervisor: the SIU review was due {hold.day(review['due_at'])} and "
                 "is still open.", now)


def _log(store: WorkingStore, review: dict, action: str, said: str, now: datetime) -> None:
    for case_id in review["claims"]:
        if store.case(case_id):
            claim_run._Run(case_id, store, None).rule(action, said, siu_review=review["id"], at=_iso(now))


def _review(store: WorkingStore, review_id: str) -> dict:
    review = store.review(review_id)
    if review is None:
        raise NotAllowed("There is no such review.", 404)
    return review


def shown_reason(words: str, cases: list[dict]) -> str:
    """The agent's reason as it may go on screen, or "" when it accuses anyone or names a claim, person or address."""
    names = set()
    for case in cases:
        holder = case["policy"]["holder"]
        names |= {holder, *holder.split(), case["policy"]["address"]}
    named = any(re.search(rf"\b{re.escape(name)}\b", words, re.IGNORECASE) for name in names)
    numbered = re.search(r"CS-\d{4}-\d+|\bhomes? \d(?![\d,]\d)", words, re.IGNORECASE)
    return "" if named or numbered or ACCUSING.search(words) else words.strip()


def _for_a_policyholder(words: str) -> bool:
    """True when a message asks for something without suggesting anyone did wrong, or naming the SIU."""
    return not (ACCUSING.search(words) or re.search(r"\bSIU\b|investigat", words, re.IGNORECASE))


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")
