"""Who may see a claim (capability 7): the adjuster it's assigned to, until the assignment ends, and every open and
every refusal is logged.

The viewer chooses a made-up person to act as, and these rules apply to that person. Real sign-in for each adjuster is
a later phase. The hosted copy's one sign-in is in front of all of it.
"""

import logging
from datetime import datetime, timedelta

from app import policyholder, sample_data
from app.store.working_store import WorkingStore

log = logging.getLogger(__name__)
# Python drops info messages that nothing handles. App Service keeps what the app prints.
printed = logging.StreamHandler()
printed.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
log.addHandler(printed)
log.setLevel(logging.INFO)

# The made-up person behind each role. The policyholder and adjuster match the approved design.
ROLES = [
    {"id": "policyholder", "role": "policyholder", "name": "Marisol Vega"},
    {"id": "policyholder-lucia", "role": "policyholder", "name": "Lucia Ibarra"},
    {"id": "adjuster", "role": "desk adjuster", "name": "Dana Whitfield"},
    {"id": "supervisor", "role": "supervisor", "name": "Renee Okafor"},
    {"id": "siu", "role": "SIU investigator", "name": "Victor Lam"},
]
# How long a surge assignment lasts, from when the case opens.
ASSIGNED_FOR = timedelta(days=30)


def person(role_id: str | None) -> dict | None:
    return next((role for role in ROLES if role["id"] == role_id), None)


def assigned_until(case: dict, who: dict) -> datetime | None:
    """When `who`'s assignment to the case ends, or None when it isn't theirs. In the demo the sample claims are the
    desk adjuster's."""
    if who["id"] != "adjuster" or case["policy_id"] not in sample_data.claim_numbers():
        return None
    return datetime.fromisoformat(case["opened_at"]) + ASSIGNED_FOR


def refusal(case: dict, who: dict | None, now: datetime, via: str = "case") -> str | None:
    """Why `who` can't see the case, or None when they can. `via` is what they're after: "case" (the adjuster's view),
    "evidence" (one of its pictures or photos), "file" (another of its addresses) or "phone" (the policyholder's
    view)."""
    case_id = case["case_id"]
    if who is None:
        return f"No one was named, so {case_id} stays closed."
    if via != "case" and policyholder.PHONES.get(who["id"]) == case["policy_id"]:
        return None  # their own pictures and phone view
    if via == "phone":
        return f"The phone view of {case_id} is only for its policyholder."
    if via == "evidence" and who["id"] == "siu" and (case.get("siu_review") or case.get("siu_linked")):
        return None  # the pictures of a claim linked to an SIU review, and nothing else of it
    until = assigned_until(case, who)
    if until is None:
        return f"{case_id} isn’t assigned to {who['name']}, so it can’t be opened."
    if now >= until:
        return f"{who['name']}’s access to {case_id} ended on {until:%b} {until.day}, {until.year}."
    return None


def record(store: WorkingStore, case_id: str, who: dict | None, now: datetime, refused: str | None) -> None:
    """Puts one open or refusal in the access log: who, when, which claim, and why it was refused."""
    entry = {
        "case_id": case_id,
        "at": now.isoformat(timespec="seconds"),
        "who": who and who["name"],
        "role": who and who["role"],
        "outcome": "refused" if refused else "opened",
        "reason": refused,
    }
    store.log_access(entry)
    log.log(
        logging.WARNING if refused else logging.INFO,
        "Claim access: %s %s %s at %s.%s",
        f"{who['name']} ({who['role']})" if who else "someone not named",
        "was refused" if refused else "opened",
        case_id,
        entry["at"],
        f" {refused}" if refused else "",
    )
