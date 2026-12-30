"""The policyholder's side of a case: the first message when the case opens, their answer, and what they send
afterwards: photos, a short note, or that they have no photo of why the home can't be lived in.

No real text message or email is sent. Messages are kept on the case and shown in the app's phone view.
"""

import re
from datetime import datetime, timezone

from app import deadline, sample_data, storm
from app.connector import ClaimsSystem, ClaimsSystemError
from app.store.working_store import WorkingStore

# The demo's policyholders with a phone view, by their role switcher id. Marisol Vega is the approved design's, and
# Lucia Ibarra (CS-2026-00440) the worked example of a photo request. The others answer only through the demo control.
POLICY_ID = "HO-3 884120"  # Marisol Vega's
PHONES = {"policyholder": POLICY_ID, "policyholder-lucia": "HO-3 880380"}
# Who messages name, with their license numbers: the desk adjuster on the claims assigned to her (app/access.py gives
# her the sample claims), and the catastrophe desk supervisor while a claim is assigned to no one. The names, license
# numbers and phone number are made up (555-0100 is a number set aside for fiction).
DESK_ADJUSTER = ("Dana Whitfield", "DEMO-0002")
SUPERVISOR = ("Renee Okafor", "DEMO-0001")
NAMES_THE_ADJUSTER = "The adjuster responsible is "
PHONE = "(941) 555-0100"
NOT_SENT = "Demo: this message isn’t really sent, because this policyholder has no phone here. No reply will come."
NO_PHOTO = "I don’t have a photo that shows why I can’t live there."
NOTE_LIMIT = 500  # characters
# A request for photos is answered by photos, never by a note alone.
_PHOTOS_ASKED = re.compile(r"\b(photo|photograph|picture)s?\b", re.IGNORECASE)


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
        _adjuster(case),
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
        "messages": [*case["messages"], reply, _from_assistant(at, _next_steps(case, damaged))],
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


def _next_steps(case: dict, damaged: bool) -> list[str]:
    if damaged:
        return [
            "This is the ClaimSurge AI assistant. Because you told us your home is damaged, I filed claim "
            f"{case['case_id']} with your insurer.",
            "Next, your claim is checked against your policy, and an adjuster, a person, decides. If something is "
            "missing, I’ll ask you here.",
            _adjuster(case),
        ]
    return [
        "This is the ClaimSurge AI assistant. Because you reported no damage, I closed your case. No claim was "
        "filed.",
        "If you find damage later, call us.",
        _adjuster(case),
    ]


def _adjuster(case: dict) -> str:
    name, license_number = DESK_ADJUSTER if case["policy_id"] in sample_data.claim_numbers() else SUPERVISOR
    return f"{NAMES_THE_ADJUSTER}{name}, Florida adjuster license {license_number}."


def naming(message: dict, case: dict) -> dict:
    """A stored message, naming the adjuster the case's claim is assigned to, as work prepared before it was may not."""
    if message["from"] != "assistant":
        return message
    return {**message, "paragraphs": [_adjuster(case) if p.startswith(NAMES_THE_ADJUSTER) else p
                                      for p in message["paragraphs"]]}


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
        _adjuster(case),
    ]
    marked = {}
    if case["policy_id"] not in PHONES.values():
        paragraphs.append(NOT_SENT)
        marked = {"not_sent": True}
    message = {**_from_assistant(at, paragraphs), "asks_for": asks_for, "link": case["case_id"], **marked}
    return {**case, "messages": [*case["messages"], message]}


def asks_for_photos(request: dict) -> bool:
    return bool(_PHOTOS_ASKED.search(f"{request['asks_for']} {request['paragraphs'][1]}"))


def answers(reply: dict, request: dict) -> bool:
    """True when what the policyholder sent answers that request: a photo, or that they have none of why the home can't
    be lived in. A note alone answers a question, never a request for photos. Nothing sent from the phone answers a
    request for an estimate."""
    if request.get("estimate_request") or "siu_review" in request:
        return False
    if reply.get("photos") or reply.get("no_photo"):
        return True
    return bool(reply.get("note")) and not asks_for_photos(request)


def open_request(case: dict) -> dict | None:
    """The message asking for something that hasn't been answered, or None. The first message isn't one: the answer
    form answers it."""
    messages = case.get("messages", [])
    for index in range(len(messages) - 1, -1, -1):
        request = messages[index]
        if request.get("asks_for"):
            replied = any(m["from"] == "policyholder" and answers(m, request) for m in messages[index + 1:])
            return None if replied else request
    return None


def waiting_for_reply(case: dict) -> bool:
    """True while a message asking the policyholder for something, the first one included, has no answer."""
    if case.get("messages") and not case.get("answer"):
        return True
    return open_request(case) is not None


def why_unlivable_request(case: dict) -> dict | None:
    """The rule's message asking for a photo of why the home can't be lived in (app/claim_run.py), or None."""
    return next((message for message in case.get("messages", []) if message.get("why_unlivable")), None)


def estimate_request(case: dict) -> dict | None:
    """The message that asked for a corrected or second estimate, answered or not, or None. It's asked for once, by
    the roof rule (app/claim_run.py) or an SIU review (app/siu_review.py), and isn't answered with photos."""
    return next((message for message in case.get("messages", []) if message.get("estimate_request")), None)


def send_photos(store: WorkingStore, case: dict, photos: list[dict], note: str = "", no_photo: bool = False) -> dict:
    """Adds what the policyholder sends from their phone: photos, a short note, or that they have no photo of why the
    home can't be lived in. A note is kept as an uploaded file is (app/claim_file.py), so it's read exactly like one:
    as evidence, never as an instruction."""
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    answer = {**case["answer"], "photos": [*case["answer"]["photos"], *photos]}
    said = [_added(len(photos))] if photos else []
    reply = {"from": "policyholder", "at": at, "photos": [photo["name"] for photo in photos]}
    if note:
        notes, day = answer.get("notes", []), deadline.day(at)
        name = f"Note {len(notes) + 1} from {case['policy']['holder'].split()[0]}, {day:%b} {day.day}"
        answer["notes"] = [*notes, {"name": name, "text": note}]
        reply["note"] = note
        said.append(note)
    if no_photo:
        answer["no_photo"] = reply["no_photo"] = True
        said.append(NO_PHOTO)
    case = {**case, "answer": answer, "messages": [*case["messages"], {**reply, "paragraphs": said}]}
    store.save_case(case)
    return case
