"""The policyholder's side of a case: the first message when the case opens, their answer, and the photos they're asked
for afterwards.

No real text message or email is sent. Messages are kept on the case and shown in the app's phone view.
"""

from datetime import datetime, timezone

from app import storm
from app.connector import ClaimsSystem, ClaimsSystemError
from app.store.working_store import WorkingStore

# The demo's policyholders with a phone view, by their role switcher id. Marisol Vega is the approved design's, and
# Lucia Ibarra (CS-2026-00440) the worked example of a photo request. The others answer only through the demo control.
POLICY_ID = "HO-3 884120"  # Marisol Vega's
PHONES = {"policyholder": POLICY_ID, "policyholder-lucia": "HO-3 880380"}
# The catastrophe desk supervisor, named on every message until a claim is assigned to an adjuster. The name,
# license number and phone number are made up (555-0100 is a number set aside for fiction).
ADJUSTER = "Renee Okafor"
LICENSE = "DEMO-0001"
PHONE = "(941) 555-0100"
NOT_SENT = "Demo: this message isn’t really sent, because this policyholder has no phone here. No reply will come."


def status(case: dict) -> str:
    """"open" until the policyholder answers, then "filed" or, with no damage, "closed"."""
    answer = case.get("answer")
    return "open" if answer is None else "filed" if answer["damaged"] else "closed"


def first_contact(case: dict, path: dict, at: str) -> dict:
    """The fields that record the first contact on a new case: its time and the message."""
    landfall = datetime.fromisoformat(path["landfall"])
    message = _from_assistant(at, [
        f"Hi {case['policy']['holder'].split()[0]}, this is the ClaimSurge AI assistant. I’m writing because "
        f"{path['name']} came through your area on {landfall:%b} {landfall.day}, and your home at "
        f"{case['policy']['address']} was in its path. We’ve opened a case for you.",
        "Is your home damaged? Open the link, answer, and add photos if you can. Stay off your roof and away "
        "from downed power lines.",
        _adjuster(),
    ])
    return {"first_contact_at": at, "messages": [{**message, "link": case["case_id"]}]}


def answer(
    claims: ClaimsSystem, store: WorkingStore, case: dict, *, damaged: bool, livable: bool | None, photos: list[dict]
) -> dict:
    """Records the policyholder's answer. Damage files the claim through the connector. No damage writes nothing
    to the claims system and closes the case."""
    if damaged:
        _file(claims, case, livable, photos)
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reply = {"from": "policyholder", "at": at, "paragraphs": _said(damaged, livable, photos),
             "photos": [photo["name"] for photo in photos]}
    case = {
        **case,
        "answer": {"damaged": damaged, "livable": livable, "photos": photos, "at": at},
        "messages": [*case["messages"], reply, _from_assistant(at, _next_steps(case["case_id"], damaged))],
    }
    store.save_case(case)
    return case


def _file(claims: ClaimsSystem, case: dict, livable: bool, photos: list[dict]) -> None:
    home = "can" if livable else "can't"
    description = f"The policyholder confirmed damage and says the home {home} be lived in."
    if photos:
        description += " Photos: " + ", ".join(photo["label"] for photo in photos) + "."
    try:
        claims.file_claim(
            case["case_id"],
            policy_id=case["policy_id"],
            loss_date=storm.load()["landfall"][:10],
            description=description,
        )
    except ClaimsSystemError:
        # An earlier try filed the claim but didn't get as far as saving the case.
        if not any(claim["claim_id"] == case["case_id"] for claim in claims.claims()):
            raise


def _said(damaged: bool, livable: bool | None, photos: list[dict]) -> list[str]:
    if not damaged:
        return ["My home has no damage."]
    home = "I can still live there." if livable else "I can’t live there right now."
    added = _added(len(photos)) if photos else "No photos yet."
    return [f"Yes, my home is damaged. {home}", added]


def _added(photos: int) -> str:
    return f"I added {photos} photo{'' if photos == 1 else 's'}."


def _next_steps(case_id: str, damaged: bool) -> list[str]:
    if damaged:
        return [
            "This is the ClaimSurge AI assistant. Because you told us your home is damaged, I filed claim "
            f"{case_id} with your insurer.",
            "Next, your claim is checked against your policy, and an adjuster, a person, decides. If something is "
            "missing, I’ll ask you here.",
            _adjuster(),
        ]
    return [
        "This is the ClaimSurge AI assistant. Because you reported no damage, I closed your case. No claim was "
        "filed.",
        "If you find damage later, call us.",
        _adjuster(),
    ]


def _adjuster() -> str:
    return f"The adjuster responsible is {ADJUSTER}, Florida adjuster license {LICENSE}."


def _from_assistant(at: str, paragraphs: list[str]) -> dict:
    """A message from the AI assistant, always with a way to reach a person."""
    return {
        "from": "assistant",
        "at": at,
        "paragraphs": paragraphs,
        "reach": f"To reach a person, call {PHONE}.",
        "phone": PHONE,
    }


def request(case: dict, at: str, ask: str, asks_for: str) -> dict:
    """The case with a new message from the assistant asking for something. Nothing is sent, and a message to a
    policyholder with no phone view says so."""
    about = "claim" if status(case) == "filed" else "case"
    paragraphs = [
        f"Hi {case['policy']['holder'].split()[0]}, this is the ClaimSurge AI assistant. I’m writing about your "
        f"{about} {case['case_id']}, because something is still needed before an adjuster, a person, can decide.",
        ask,
        _adjuster(),
    ]
    marked = {}
    if case["policy_id"] not in PHONES.values():
        paragraphs.append(NOT_SENT)
        marked = {"not_sent": True}
    message = {**_from_assistant(at, paragraphs), "asks_for": asks_for, "link": case["case_id"], **marked}
    return {**case, "messages": [*case["messages"], message]}


def open_request(case: dict) -> dict | None:
    """The message asking for something that hasn't been answered, or None. The first message isn't one: the answer
    form answers it."""
    for message in reversed(case.get("messages", [])):
        if message["from"] == "policyholder":
            return None
        if message.get("asks_for"):
            return message
    return None


def estimate_request(case: dict) -> dict | None:
    """The message that asked for a corrected or second estimate, answered or not, or None. It's asked for once, by
    the roof rule (app/claim_run.py) or an SIU review (app/siu_review.py), and isn't answered with photos."""
    return next((message for message in case.get("messages", []) if message.get("estimate_request")), None)


def send_photos(store: WorkingStore, case: dict, photos: list[dict]) -> dict:
    """Adds the photos the assistant asked for to the policyholder's answer."""
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reply = {"from": "policyholder", "at": at, "paragraphs": [_added(len(photos))],
             "photos": [photo["name"] for photo in photos]}
    case = {
        **case,
        "answer": {**case["answer"], "photos": [*case["answer"]["photos"], *photos]},
        "messages": [*case["messages"], reply],
    }
    store.save_case(case)
    return case
