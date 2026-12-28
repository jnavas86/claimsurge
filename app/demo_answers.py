"""The supervisor's demo control: the sample policyholders who don't use the app answer as their sample claims say,
with their sample photos, and the coordinator works each claim (app/claim_run.py), a few claims side by side.

Marisol Vega answers herself, in the policyholder's view, and her claim is worked then. Lucia Ibarra can too; if she
hasn't, the control plays her answer. A sample policyholder who hasn't been reached is left alone. A message to a
policyholder with no phone view is marked as not sent and stays unanswered. Nothing here approves, denies or pays.
"""

import asyncio
from datetime import datetime, timezone

from app import claim_queue, claim_run, deadline, photos, policyholder, sample_data, storm
from app.store.working_store import WorkingStore
from app.work import Work

# Starts the description of every claim filed this way, in the insurer's claims system.
SIMULATED = "Simulated answer (demo)."
# Claims worked side by side. Four keeps the demo control within 2 to 3 minutes, inside the model's 150 requests and
# 150,000 tokens a minute (infra/main.bicep).
AT_ONCE = 4


class _SimulatedClaims:
    """The claims connector, with each claim it files saying that the answer was simulated, and holding the claim's
    made-up notice day."""

    def __init__(self, claims, notice_received: str | None):
        self._claims, self._notice_received = claims, notice_received

    def file_claim(self, claim_id: str, *, description: str, **claim) -> dict:
        return self._claims.file_claim(claim_id, description=f"{SIMULATED} {description}",
                                       notice_received=self._notice_received, **claim)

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
    """A filed claim with something the agents haven't read, such as after a run that got no answer."""
    return claim_run.needs_work(case)


def pending(store: WorkingStore) -> list[dict]:
    """The cases the control still has work for, in case number order."""
    return [case for case in store.cases() if to_play(case) or to_check(case)]


class Control:
    """One press of the demo control: the claims it still has, AT_ONCE of them worked side by side, and each one
    reported once, as soon as it's done."""

    def __init__(self, work: Work):
        self.work = work
        self.left: list[str] = []
        self.running: dict[asyncio.Task, str] = {}
        self.one_request_at_a_time = asyncio.Lock()

    async def next(self, claims, store: WorkingStore, team, *, restart: bool) -> dict | None:
        """The next claim done, or None when none is left. `restart` starts a new press."""
        async with self.one_request_at_a_time:
            if restart:
                self.left = [case["case_id"] for case in await asyncio.to_thread(pending, store)]
                self.running = {}
            chosen = self.left[: AT_ONCE - len(self.running)]
            del self.left[: len(chosen)]
            # Filed first and then started together, so they run side by side.
            for case_id, why in await asyncio.to_thread(_prepare, claims, store, chosen):
                self.running[self.work.start(case_id, store, team, why)] = case_id
            if not self.running:
                return None
            done, _ = await asyncio.wait(self.running, return_when=asyncio.FIRST_COMPLETED)
            task = done.pop()
            case_id = self.running.pop(task)
            case = store.case(case_id)
            if task.cancelled() or case is None:  # reset while the agents were working
                self.left, self.running = [], {}
                return None
            return {"case_id": case_id, "holder": case["policy"]["holder"], "answered": claim_queue.checked(case)}


def _prepare(claims, store: WorkingStore, case_ids: list[str]) -> list[tuple[str, str]]:
    """Plays the answers still to play, one at a time, and says for each claim why it's worked."""
    ready = []
    for case_id in case_ids:
        case = store.case(case_id)
        if case is None:
            continue
        if to_play(case):
            play(claims, store, case)
            ready.append((case_id, "The demo control played the policyholder’s answer."))
        else:
            ready.append((case_id, "The demo control asked for this claim to be checked."))
    return ready


def play(claims, store: WorkingStore, case: dict) -> None:
    """The sample policyholder confirms damage, as their sample claim says, marked as a simulated answer. The claim
    gets the sample's made-up notice day, so the deadlines differ."""
    sent = sample_data.sample_claims()[case["policy_id"]]
    notice = deadline.made_up_notice(sent, datetime.now(timezone.utc), storm.load()["landfall"])
    case = policyholder.answer(
        _SimulatedClaims(claims, notice),
        store,
        case,
        damaged=True,
        livable=sent["says_home_is_livable"],
        photos=photos.sample_photos(case["policy_id"]),
    )
    case["answer"]["simulated"] = True
    store.save_case(case)


def summary(store: WorkingStore) -> dict:
    """Where the control stands, and what the agents' work has cost."""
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
        "cost_usd": round(sum(e["cost_usd"] for case in cases for e in case.get("agent_log", [])), 6),
    }
