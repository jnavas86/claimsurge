"""SIU reviews (capability 8). When a rule finds repair estimates from one contractor that match line by line
(app/estimate_match.py), the fraud agent judges them (app/agents/fraud.py). If it asks for a review, gives no answer or
can't be asked at the day's limit on model use, one flag opens listing the linked claims: their repair payments are held
(app/hold.py) and each policyholder is asked for a second estimate, unless one was asked for already (app/claim_run.py).
A claim that matches later joins it without another model call. A repair approved before the review stands: that claim
is linked, and nothing on it is held. The SIU investigator clears or confirms the review, and one still open at its due
date is escalated to the supervisor.

The review record, with the investigator's notes, is kept in the working store apart from the cases. Each held case
carries only what the adjuster may see. Nothing here approves, denies or pays, and nothing here can reach the claims
system: it's told which homes are already approved. The words it puts on screens describe the evidence, never a
suspicion about anyone.
"""

import asyncio
import re
import threading
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from app import access, claim_run, estimate_match, hold, model_use, policyholder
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
# One change to the reviews at a time: the screens' requests run on their own threads.
_changing = threading.Lock()


class NotAllowed(Exception):
    """Something the investigator can't do as asked. The message says why."""

    def __init__(self, why: str, status: int = 409):
        super().__init__(why)
        self.status = status


async def compare(case_id: str, store: WorkingStore, team: "Team", now: Callable[[], datetime],
                  approved_already: Callable[[str], bool] | None = None) -> None:
    """The check after a claim is worked (app/work.py runs one at a time). Without another filed claim whose estimate
    matches this one's, it does nothing, and calls no model. `approved_already` says whether a claim's repair is."""
    case = store.case(case_id)
    if (team.fraud is None or case is None or case.get("siu_review") or case.get("siu_linked")
            or policyholder.status(case) != "filed"):
        return
    others = estimate_match.matching(case, [each for each in store.cases() if policyholder.status(each) == "filed"])
    if not others:
        return
    run = claim_run._Run(case_id, store, team)
    matched = {other["case_id"] for other in others}
    joined = next((r for r in store.reviews() if r["status"] == OPEN and matched & set(r["matched"])), None)
    if joined:
        said = "Its estimate matches the ones under SIU review, so it joined that review."
        await _hold(store, team, joined, {case_id: run}, {case_id}, "join_review", said, now, approved_already)
        return

    contractor = estimate_match.estimate_of(case)["contractor"]
    group = sorted([case, *others], key=lambda each: each["case_id"])
    found = f"{len(others)} from {contractor} match{'es' if len(others) == 1 else ''} it line by line"
    run.rule("compare_estimates", f"Compared the repair estimate with the other claims’: {found}.", at=_iso(now()))
    # At the day's limit no agent starts (capability 11). The match alone then puts it in front of a person.
    judged = None
    if not model_use.reached():
        judged = await team.fraud.judge(contractor, [estimate_match.facts(each) for each in group])
    group = [store.case(each["case_id"]) for each in group]
    if None in group:  # reset while the agent was judging
        return
    judgment = judged and judged.judgment
    review_it = judgment is None or judgment.verdict == "review"
    reason = shown_reason(judgment.reason, group) if judgment else ""
    if judged:
        run.add({
            "agent": "comparison", "decided_by": "agent", "action": "ask_review" if review_it else "no_review",
            "asked": "Judge whether the matching estimates need an SIU review.",
            "reason": reason or estimate_match.evidence(group), "at": _iso(now()), **judged.log,
        })
    if not review_it:
        return
    # "claims" are the ones it holds. "matched" also has those covered by an earlier review or approved already.
    review = {
        "id": f"review-{uuid.uuid4().hex[:8]}", "contractor": contractor, "claims": [], "matched": [], "status": OPEN,
        "opened_at": _iso(now()), "due_at": _iso(now() + DUE_AFTER), "escalated_at": None, "evidence": "",
        "reason": reason, "judged": judgment is not None, "notes": [], "outcome": None,
    }
    runs = {each["case_id"]: run if each["case_id"] == case_id else claim_run._Run(each["case_id"], store, team)
            for each in group if not each.get("siu_review")}
    if judgment:
        said = "The comparison agent asked for an SIU review."
    elif judged:
        said = "The comparison agent gave no answer, so an SIU review is open for a person to look."
    else:
        said = ("Today’s limit on model use is reached, so the comparison agent wasn’t asked, and an SIU review is open "
                "for a person to look.")
    members = {each["case_id"] for each in group}
    await _hold(store, team, review, runs, members, "hold_estimate", said, now, approved_already)


async def _hold(store: WorkingStore, team: "Team", review: dict, runs: dict, matched: set, action: str, said: str,
                now: Callable[[], datetime], approved_already: Callable[[str], bool] | None) -> None:
    """Puts claims into a review: holds their estimates, logs why on each, and asks for a second estimate. A claim
    whose repair is already approved is linked and nothing more: that approval stands."""
    with _changing:
        current = store.review(review["id"])
        if current and current["status"] != OPEN:  # closed while the agent was judging
            return
        review = current or review
        approved = {case_id for case_id in runs if approved_already and approved_already(case_id)}
        held = {case_id: run for case_id, run in runs.items() if case_id not in approved}
        review["claims"] = sorted({*review["claims"], *held})
        review["matched"] = sorted({*review["matched"], *matched})
        review["evidence"] = estimate_match.evidence([store.case(each) for each in review["matched"]])
        store.save_review(review)
        show(store, review)
        due = hold.day(review["due_at"])
        for case_id, run in runs.items():
            if case_id in approved:
                case = store.case(case_id)
                case["siu_linked"] = review["id"]  # so the investigator can see its pictures
                store.save_case(case)
                run.rule("link_review", "Its estimate matches others under SIU review. Its repair was approved before "
                                        "the review, so that approval stands and nothing is held.", at=_iso(now()))
            else:
                run.rule(action, f"{said} The repair estimate is on hold, and the review is due {due}.",
                         evidence=review["evidence"], siu_review=review["id"], at=_iso(now()))
    await _ask_for_second_estimates(store, team, review, list(held.values()), now)


async def _ask_for_second_estimates(store: WorkingStore, team: "Team", review: dict, runs: list,
                                    now: Callable[[], datetime]) -> None:
    """Independent evidence, so each claim keeps moving. The policyholder assistant words the request. A claim already
    asked for an estimate, by the roof rule (app/claim_run.py), isn't asked again."""
    asking = []
    for run in runs:
        case = store.case(run.case_id)
        if policyholder.estimate_request(case):
            _link_request(store, review, run, now)
        elif policyholder.open_request(case):
            run.rule("wait_for_reply", "A message to the policyholder is still unanswered, so no second estimate was "
                                       "asked for.", at=_iso(now()))
        else:
            asking.append(run)
    # Past the claim's four specialist calls, or the day's limit on model use, the rules word it themselves.
    callers = [] if model_use.reached() else [
        run for run in asking if claim_run.specialist_calls(store.case(run.case_id)) < claim_run.SPECIALIST_CALLS]
    written = await asyncio.gather(*(team.assistant.write(REQUEST, store.case(run.case_id)) for run in callers))
    replies = {run.case_id: reply for run, reply in zip(callers, written)}
    if store.review(review["id"])["status"] != OPEN:  # closed while the assistant was writing
        return
    for run in asking:
        case = store.case(run.case_id)
        if case is None:  # reset while the assistant was writing
            continue
        reply = replies.get(run.case_id)
        entry = reply and {
            "agent": "policyholder_assistant", "decided_by": "rule", "action": "write_message", "asked": ASKS_FOR,
            "reason": "Ask for independent evidence while the SIU reviews.", "siu_review": review["id"],
            "at": _iso(now()), **reply.log,
        }
        if policyholder.estimate_request(case):  # the roof rule asked while the assistant was writing
            if entry:  # the call was made, so it's logged with its cost
                run.add({**entry, "came_back": "Not put on the case: an estimate had just been asked for."})
            _link_request(store, review, run, now)
            continue
        words = reply.message if reply and reply.message and _for_a_policyholder(reply.message) else MESSAGE
        case = policyholder.request(case, _iso(now()), words, asks_for=ASKS_FOR)
        case["messages"][-1].update(siu_review=review["id"], estimate_request=True)
        store.save_case(case)
        marked = " Marked as not really sent." if case["messages"][-1].get("not_sent") else ""
        came_back = f"Message on the case: \"{words}\"{marked}"
        if entry:
            run.add({**entry, "came_back": came_back})
        else:
            run.rule("ask_second_estimate", came_back, siu_review=review["id"], at=_iso(now()))


def _link_request(store: WorkingStore, review: dict, run, now: Callable[[], datetime]) -> None:
    """The claim's earlier request for an estimate becomes the review's, so it isn't asked twice and the investigator
    sees that it was asked."""
    case = store.case(run.case_id)
    policyholder.estimate_request(case)["siu_review"] = review["id"]
    store.save_case(case)
    run.rule("link_request", "A corrected or second estimate was already asked for, so the SIU review doesn’t ask "
                             "again.", siu_review=review["id"], at=_iso(now()))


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
    with _changing:
        review = _review(store, review_id)
        if not text.strip():
            raise NotAllowed("Write the note first.", 422)
        review["notes"].append({"at": _iso(now), "by": who, "text": text.strip()})
        store.save_review(review)


def close_review(store: WorkingStore, review_id: str, who: str, outcome: str, reason: str, now: datetime) -> None:
    """The investigator clears the review or confirms its finding. Neither approves or pays anything."""
    with _changing:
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
    with _changing:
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
