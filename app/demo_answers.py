"""The supervisor's demo control: the sample policyholders who don't use the app answer as their sample claims say,
with their sample photos, and each claim gets its checklist and labels from the evidence agent (app/checklist_run.py).

Marisol Vega answers herself, in the policyholder's view, and her claim is checked here once she has. A sample
policyholder who hasn't been reached is left alone. Nothing here approves, denies or pays anything.
"""

import asyncio

from app import claim_queue, photos, policyholder, sample_data
from app.checklist_run import fill_checklist
from app.claim_file import claim_file
from app.store.working_store import WorkingStore

# Starts the description of every claim filed this way, in the insurer's claims system.
SIMULATED = "Simulated answer (demo)."


class _SimulatedClaims:
    """The claims connector, with each claim it files saying that the answer was simulated."""

    def __init__(self, claims):
        self._claims = claims

    def file_claim(self, claim_id: str, *, description: str, **claim) -> dict:
        return self._claims.file_claim(claim_id, description=f"{SIMULATED} {description}", **claim)

    def claims(self) -> list[dict]:
        return self._claims.claims()


def to_play(case: dict) -> bool:
    """A sample policyholder who confirms damage in the sample data and hasn't answered here."""
    sent = sample_data.sample_claims().get(case["policy_id"])
    return bool(
        sent
        and sent["policyholder_confirmed"]
        and case.get("answer") is None
        and case["policy_id"] != policyholder.POLICY_ID
    )


def to_check(case: dict) -> bool:
    """A filed claim with no checklist yet, or whose last check got no answer from the evidence agent."""
    return policyholder.status(case) == "filed" and not claim_queue.checked(case)


def pending(store: WorkingStore, after: str = "") -> list[dict]:
    """The cases the control still has work for, in case number order, starting after case `after`."""
    return [case for case in store.cases() if case["case_id"] > after and (to_play(case) or to_check(case))]


def play(claims, store: WorkingStore, case: dict) -> None:
    """The sample policyholder confirms damage, as their sample claim says, marked as a simulated answer."""
    sent = sample_data.sample_claims()[case["policy_id"]]
    case = policyholder.answer(
        _SimulatedClaims(claims),
        store,
        case,
        damaged=True,
        livable=sent["says_home_is_livable"],
        photos=photos.sample_photos(case["policy_id"]),
    )
    case["answer"]["simulated"] = True
    store.save_case(case)


async def work_on(claims, store: WorkingStore, reader, case: dict) -> bool:
    """Plays the case's answer if it's still to play, then checks the claim. True when the evidence agent answered."""
    from app.claim_run import inputs_read  # on first use: it loads Agent Framework, which slows the app's start

    case_id = case["case_id"]
    if to_play(case):
        await asyncio.to_thread(play, claims, store, case)
    claim = claim_file(store.case(case_id))
    await fill_checklist(case_id, store, reader)
    case = store.case(case_id)
    # Recorded as the coordinator records it, so it doesn't pay to read the same things again.
    case["agent_log"][-1]["inputs"] = inputs_read(claim)
    store.save_case(case)
    return claim_queue.checked(case)


def summary(store: WorkingStore) -> dict:
    """Where the control stands, and what the evidence agent's checks have cost."""
    cases = store.cases()
    samples = sample_data.sample_claims()
    filed = [case for case in cases if policyholder.status(case) == "filed"]
    return {
        "cases": len(cases),
        "to_play": sum(to_play(case) for case in cases),
        "to_do": sum(to_play(case) or to_check(case) for case in cases),
        "checked": sum(claim_queue.checked(case) for case in filed),
        "not_reached": sum(
            case["policy_id"] in samples and not samples[case["policy_id"]]["policyholder_confirmed"] for case in cases
        ),
        "cost_usd": round(
            sum(e["cost_usd"] for case in cases for e in case.get("agent_log", []) if e.get("agent") == "evidence"), 6
        ),
    }
