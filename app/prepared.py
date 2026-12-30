"""Claims the same agents worked before the demo, to open when a live run is slow or fails (capability 4).

scripts/prepare_claims.py made data/prepared-claims.json by running the published agents on sample claims, through
the app's own code (work_before_demo). Opening one puts their work on its case, marked as prepared earlier, and files
its claim through the connector. A claim with work of its own in this demo keeps it. Nothing here approves, denies or
pays.
"""

import json
from datetime import datetime, timezone
from functools import cache

from app import cases, claim_queue, claim_run, deadline, demo_answers, hold, policyholder, sample_data, storm
from app.connector import ClaimsSystem, ClaimsSystemError, in_memory
from app.store import working_store
from app.store.working_store import WorkingStore

PREPARED = sample_data.DATA / "prepared-claims.json"
# What the prepared work puts on a case. The case keeps what the storm gave it: its policy, pictures and opening.
WORK = ("answer", "messages", "first_contact_at", "checklist", "agent_log", "evidence_orders")


@cache
def prepared() -> dict[str, dict]:
    """The prepared claims, by case number. None without the file, and the app works as before."""
    if not PREPARED.exists():
        return {}
    claims = json.loads(PREPARED.read_text(encoding="utf-8"))["claims"]
    return {claim["case_id"]: claim for claim in claims}


def can_open(case: dict, record: dict | None) -> bool:
    """True when there is prepared work for the case and it has none of its own to lose: no answer yet, or a claim
    the agents haven't checked, with no decision on it and nothing the adjuster's assistant had the agents do.
    `record` is the claim in the claims system."""
    if case["case_id"] not in prepared() or case.get("prepared_earlier"):
        return False
    status = policyholder.status(case)
    if status == "closed" or (record and record["decisions"]) or _done_for_the_adjuster(case):
        return False
    return status == "open" or not claim_queue.checked(case)


def _done_for_the_adjuster(case: dict) -> bool:
    """True when the adjuster's assistant had the agents read, write or record something on the case."""
    return any(
        entry.get("requested_by")
        and (entry["agent"] in ("evidence", "policyholder_assistant") or entry.get("action") == "record_order")
        for entry in case.get("agent_log", [])
    )


def with_work(case: dict) -> dict:
    """The case as the prepared agents left it. What the adjuster asked its assistant stays in the log, and so does an
    SIU review's part: its steps and its request to the policyholder."""
    saved = prepared()[case["case_id"]]
    kept = [entry for entry in case.get("agent_log", []) if entry.get("requested_by") or "siu_review" in entry
            or entry["agent"] == "comparison" or entry.get("action") == "compare_estimates"]
    asked = [message for message in case.get("messages", []) if "siu_review" in message]
    work = {key: saved[key] for key in WORK}
    # Work prepared before claims were assigned a name carries the supervisor's in its messages.
    messages = [policyholder.naming(message, case) for message in saved["messages"]]
    return {**case, **work, "agent_log": [*saved["agent_log"], *kept], "messages": [*messages, *asked],
            "prepared_earlier": saved["prepared_at"]}


def open_on(claims: ClaimsSystem, store: WorkingStore, case: dict) -> None:
    """Files the claim, unless it's filed already, and puts the prepared work on the case. An SIU review the case is in
    keeps its hold on that work."""
    case_id = case["case_id"]
    sample = sample_data.sample_claims()[case["policy_id"]]
    landfall = storm.load()["landfall"]
    try:
        claims.file_claim(
            case_id,
            policy_id=case["policy_id"],
            loss_date=landfall[:10],
            description=f"Prepared earlier (demo). {prepared()[case_id]['description']}",
            notice_received=deadline.made_up_notice(sample, datetime.now(timezone.utc), landfall),
        )
    except ClaimsSystemError:  # filed already, such as by the run that got no answer
        if not claims.claim(case_id):
            raise
    worked = with_work(case)
    worked["checklist"] = hold.applied(worked["checklist"], worked)
    store.save_case(worked)


async def work_before_demo(case_id: str, team) -> dict:
    """Has the agents work one sample claim, from the storm to their last step, and returns what to keep. It all
    happens in memory, with the sample answer played and marked as simulated, as the demo control does it."""
    claims, store = in_memory(), working_store.in_memory()
    sample_data.load(claims)
    cases.open_cases(claims, store)
    demo_answers.play(claims, store, store.case(case_id))
    await claim_run.work_claim(case_id, store, team, "Prepared before the demo.")
    case = store.case(case_id)
    if not claim_queue.checked(case):
        raise RuntimeError(f"The agents didn't check {case_id}: {case['agent_log'][-1]}")
    return {
        "case_id": case_id,
        "prepared_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "description": claims.claim(case_id)["description"],
        **{key: case.get(key, []) for key in WORK},
    }
